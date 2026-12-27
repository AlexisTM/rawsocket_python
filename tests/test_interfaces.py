"""Real traffic over a veth pair. Needs root and RAWSOCKET_VETH=<name>,<peer>."""

import os
import socket
import threading
import time

import pytest

from rawsocketpy import RawAsyncServer, RawRequestHandler, RawSocket, get_hw
from rawsocketpy.pcap import PcapSocket

if "RAWSOCKET_VETH" not in os.environ:
    pytest.skip("RAWSOCKET_VETH is not set", allow_module_level=True)

LEFT, RIGHT = os.environ["RAWSOCKET_VETH"].split(",")
PROTOCOL = 0xEEFA


def native(interface, protocol=PROTOCOL):
    return RawSocket(interface, protocol)


def pcap(interface, protocol=PROTOCOL):
    sock = PcapSocket(interface, protocol, get_hw(interface))
    return RawSocket(interface, protocol, sock)


@pytest.fixture(params=[(native, native), (native, pcap), (pcap, native), (pcap, pcap)])
def pair(request):
    left, right = request.param[0](LEFT), request.param[1](RIGHT)
    left.sock.settimeout(1)
    right.sock.settimeout(1)
    yield left, right
    left.close()
    right.close()


def test_exchange(pair):
    left, right = pair
    left.send(b"x" * 8000)
    packet = right.recv()
    assert packet.data == b"x" * 8000
    assert packet.src == get_hw(LEFT)
    right.send("reply", dest=packet.src)
    assert left.recv().data == b"reply"


def test_other_ethertypes_and_own_frames_are_ignored(pair):
    left, right = pair
    left.send("other", ethertype=b"\xee\xfb")
    left.send("mine")
    assert right.recv().data == b"mine"
    with pytest.raises(socket.timeout):
        left.recv()


def test_dup_outlives_the_original(pair):
    copy = pair[1].dup()
    copy.sock.settimeout(1)
    pair[1].close()
    pair[0].send("dup")
    assert copy.recv().data == b"dup"
    copy.close()


def test_closing_pcap_unblocks_recv():
    sock = pcap(RIGHT)
    errors = []

    def recv():
        try:
            sock.recv()
        except OSError as e:
            errors.append(e)

    thread = threading.Thread(target=recv, daemon=True)
    thread.start()
    time.sleep(0.05)
    sock.close()
    thread.join(2)
    assert len(errors) == 1


def test_async_server():
    class Handler(RawRequestHandler):
        def handle(self):
            received.append(self.packet.data)
            self.server.stop()

    received = []
    server = RawAsyncServer(RIGHT, PROTOCOL, Handler)
    sender = native(LEFT)
    sender.send("hello")
    server.spin()
    server.close()
    sender.close()
    assert received == [b"hello"]
