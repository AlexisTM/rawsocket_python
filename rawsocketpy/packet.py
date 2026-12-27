from .util import to_str

HEADER_SIZE = 14


class RawPacket:
    """RawPacket is the resulting data container of the RawSocket class.

    It reads raw data and stores the MAC source, MAC destination, the Ethernet type and the data payload.

    RawPacket.success is true if the packet is successfuly read.
    """

    def __init__(self, data):
        """A really simple class.

        :param data: raw ethernet II frame coming from the socket library, as bytes
        :type data: bytes or bytearray
        """
        self.dest = data[0:6]
        """:description: Destination MAC address
        :type: bytes or bytearray"""
        self.src = data[6:12]
        """:description: Source MAC address
        :type: bytes or bytearray"""
        self.type = data[12:14]
        """:description: Ethertype
        :type: bytes or bytearray"""
        self.data = data[HEADER_SIZE:]
        """:description: Payload received
        :type: bytes or bytearray"""
        self.success = len(data) >= HEADER_SIZE
        """:description: False if the frame is too short to hold an Ethernet header
        :type: bool"""

    def __repr__(self):
        return "".join(
            [
                to_str(self.src),
                " == 0x",
                to_str(self.type, separator=""),
                " => ",
                to_str(self.dest),
                " - ",
                "OK" if self.success else "FAILED",
            ]
        )

    def __str__(self):
        return "".join(
            [self.__repr__(), ":\n", self.data.decode("utf-8", "backslashreplace")]
        )
