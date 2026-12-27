import socket
import sys
import time

from .packet import RawPacket
from .pcap import PcapSocket, device_name
from .util import get_hw, protocol_to_ethertype, to_bytes

# Largest frame the kernel can hand over, jumbo and GRO frames included.
MAX_FRAME_SIZE = 65535


def _field(name, value, size):
    data = to_bytes(value)
    if len(data) != size:
        raise ValueError(f"{name} has to be {size} bytes long, got {len(data)}")
    return data


class RawSocket:
    """RawSocket is using the socket library to send raw ethernet frames, using socket.SOCK_RAW, or Npcap on Windows.

    It has a similar API to the socket library: send/recv/close/dup.
    """

    BROADCAST = b"\xff\xff\xff\xff\xff\xff"
    """:description: Default MAC address: ``"\\xff\\xff\\xff\\xff\\xff\\xff"``"""

    socket_class = socket.socket
    sleep = staticmethod(time.sleep)

    def __init__(self, interface, protocol, sock=None, no_recv_protocol=False):
        """

        :param interface: interface to be used.
        :type interface: str
        :param protocol: Ethernet II protocol, from 0 to 65535
        :type protocol: int
        :param sock: Socket to be used (default None), if not given, a new one will be created.
        :type sock: socket.socket
        :param no_recv_protocol: If true (default False), the socket will not subscribe to anything, recv will just block.
        :type no_recv_protocol: bool
        """
        if not 0 <= protocol <= 0xFFFF:
            raise ValueError("Protocol has to be in the range 0 to 65535")
        self.no_recv_protocol = no_recv_protocol
        self.non_processed_protocol = protocol
        self.protocol = socket.htons(protocol)
        self.ethertype = protocol_to_ethertype(protocol)
        self.interface = interface
        self.mac = get_hw(self.interface)
        """:description: Source MAC address used for communications - could be modified after initialization
        :type: str/bytes/bytearray"""
        self.sock = self.sock_create(
            self.interface, 0 if no_recv_protocol else protocol, sock
        )
        self.close = self.sock.close

    def dup(self):
        """Duplicates the RawSocket"""
        return type(self)(
            self.interface,
            self.non_processed_protocol,
            self.sock.dup(),
            self.no_recv_protocol,
        )

    @classmethod
    def sock_create(cls, interface, protocol, sock=None):
        """Open the socket, ``protocol`` being in host byte order"""
        if sock is not None:
            return sock
        if sys.platform == "win32":
            return PcapSocket(
                device_name(interface), protocol, get_hw(interface), cls.sleep
            )
        # Protocol 0 receives nothing until bind, else frames of other interfaces slip in.
        sock = cls.socket_class(socket.AF_PACKET, socket.SOCK_RAW, 0)
        try:
            sock.bind((interface, protocol))
        except Exception:
            sock.close()
            raise
        return sock

    def send(self, msg, dest=None, ethertype=None):
        """Sends data through the socket.

        :param msg: Payload to be sent
        :type msg: str/bytes/bytearray
        :param dest: recipient such as ``"\\xff\\x12\\x32\\x34\\x41\\x42"`` or ``bytes([1,2,3,4,5,6])``. It will broadcast if no given default(None)
        :type dest: str/bytes/bytearray
        :param ethertype: Allow to send data using a different ethertype using the same socket. Default is the protocol given in the constructor.
        :type ethertype: str/bytes/bytearray
        """
        if ethertype is None:
            ethertype = self.ethertype
        if dest is None:
            dest = self.BROADCAST
        payload = to_bytes(
            _field("dest", dest, 6),
            _field("mac", self.mac, 6),
            _field("ethertype", ethertype, 2),
            msg,
        )
        self.sock.send(payload)

    def recv(self):
        """Receive data from the socket on the protocol provided in the constructor

        Blocks until data arrives. A timeout can be implemented using the socket timeout.

        :rtype: RawPacket
        """
        data = self.sock.recv(MAX_FRAME_SIZE)
        return RawPacket(data)

    def __str__(self):
        return self.interface
