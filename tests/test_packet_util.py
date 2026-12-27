import subprocess
import sys
from enum import IntEnum

import pytest

from rawsocketpy import RawPacket, get_hw, to_bytes, to_str

HEADER = bytes(range(12)) + b"\xee\xfa"


def test_packet_fields():
    packet = RawPacket(HEADER + b"data")
    assert (packet.dest, packet.src) == (HEADER[:6], HEADER[6:12])
    assert (packet.type, packet.data, packet.success) == (b"\xee\xfa", b"data", True)


def test_short_packet_is_not_a_success():
    assert not RawPacket(HEADER[:-1]).success
    assert "FAILED" in str(RawPacket(b"abc"))


def test_binary_packet_is_printable():
    assert str(RawPacket(HEADER + b"a\xff")).endswith("a\\xff")


def test_to_bytes():
    class Code(IntEnum):
        ACK = 6

    assert to_bytes(1, "\xff", [2, (3, b"4")], Code.ACK) == b"\x01\xff\x02\x034\x06"
    assert to_bytes(memoryview(b"hi"), bytearray(b"!")) == b"hi!"


@pytest.mark.parametrize("value", [None, True, 1.5, {}, [None]])
def test_to_bytes_rejects_unsupported_types(value):
    with pytest.raises(TypeError):
        to_bytes(value)


def test_to_str():
    assert to_str(bytes([1, 16, 5])) == "01:10:05"


def test_import_has_no_side_effect():
    code = "import socket; s = socket.socket; import rawsocketpy; assert socket.socket is s"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, check=True)
    assert done.stdout == b""


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_windows_interface_lookup():
    import psutil

    from rawsocketpy.pcap import device_name

    name = next(
        name
        for name, addrs in psutil.net_if_addrs().items()
        if any(a.family == psutil.AF_LINK and a.address for a in addrs)
    )
    assert len(get_hw(name)) == 6
    assert device_name(name).startswith("\\Device\\NPF_{")
