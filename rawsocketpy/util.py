import socket
import struct
import sys

if sys.platform == "win32":
    import psutil

    def get_hw(ifname):
        addrs = psutil.net_if_addrs()
        if ifname not in addrs:
            raise ValueError(f"Interface '{ifname}' not found")

        for snic in addrs[ifname]:
            if snic.family == psutil.AF_LINK:
                mac_str = snic.address.replace("-", ":")
                mac_bytes = bytearray(int(b, 16) for b in mac_str.split(":"))
                return mac_bytes

        raise ValueError(f"No MAC address found for interface '{ifname}'")

else:
    import fcntl

    SIOCGIFHWADDR = 0x8927

    def get_hw(ifname):
        """Returns the MAC address of the interface.

        :param ifname: Interface name such as ``wlp2s0``
        :type ifname: str
        :rtype: bytes
        """
        request = struct.pack("256s", ifname[:15].encode("utf-8"))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            info = fcntl.ioctl(s.fileno(), SIOCGIFHWADDR, request)
        return info[18:24]


def to_str(data, separator=":"):
    """Stringify hexadecimal input;

    :param data: Raw data to print
    :type data: str or bytes or bytearray
    :param separator: The separator to be used **between** the two digits hexadecimal data.
    :type separator: str

    >>> to_str(bytes([1,16,5]))
    '01:10:05'
    >>> to_str(bytes([1,16,5]), separator="")
    '011005'
    """
    if type(data) is str:
        return separator.join(["{:02x}".format(ord(c)) for c in data])
    if type(data) in [bytes, bytearray]:
        return separator.join(["{:02x}".format(c) for c in data])
    else:
        return str(data)


def protocol_to_ethertype(protocol):
    """Convert the int protocol to a two byte chr.

    :param protocol: The protocol to be used such as 0x8015
    :type protocol: int
    :rtype: str
    """
    return chr((protocol & 0xFF00) >> 8) + chr(protocol & 0x00FF)


def to_bytes(*data):
    """Flatten the arrays and Converts data to a bytearray

    :param data: The data to be converted
    :type data: [int, bytes, bytearray, memoryview, str, [int], [bytes], [bytearray], [str]]
    :rtype: bytearray
    :raises TypeError: if a type is not supported

    >>> to_bytes("123")
    bytearray(b'123')
    >>> to_bytes(1, 2, 3)
    bytearray(b'\\x01\\x02\\x03')
    >>> to_bytes("\\xff", "\\x01\\x02")
    bytearray(b'\\xff\\x01\\x02')
    >>> to_bytes(1, 2, 3, [4,5,6])
    bytearray(b'\\x01\\x02\\x03\\x04\\x05\\x06')
    >>> to_bytes(bytes([1,3,4]), bytearray([6,7,8]), "\\xff")
    bytearray(b'\\x01\\x03\\x04\\x06\\x07\\x08\\xff')
    """
    result = bytearray()
    for d in data:
        if isinstance(d, (tuple, list)):
            result += to_bytes(*d)
        elif isinstance(d, int) and not isinstance(d, bool):
            result.append(d)
        elif isinstance(d, str):
            result += d.encode("latin-1")
        elif isinstance(d, (bytes, bytearray, memoryview)):
            result += bytes(d)
        else:
            raise TypeError(f"Cannot convert {type(d).__name__} to bytes")
    return result
