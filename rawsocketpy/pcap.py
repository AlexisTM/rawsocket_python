"""Minimal socket-like wrapper around libpcap, used on Windows through Npcap."""

import ctypes
import ctypes.util
import os
import socket
import sys
import threading
import time

ETH_P_ALL = 3
SNAPLEN = 65535
POLL_DELAY = 0.001
NETMASK_UNKNOWN = 0xFFFFFFFF
ERRBUF_SIZE = 256


class _PacketHeader(ctypes.Structure):
    _fields_ = [
        ("tv_sec", ctypes.c_long),
        ("tv_usec", ctypes.c_long),
        ("caplen", ctypes.c_uint32),
        ("len", ctypes.c_uint32),
    ]


class _BpfProgram(ctypes.Structure):
    _fields_ = [("bf_len", ctypes.c_uint), ("bf_insns", ctypes.c_void_p)]


_lib = None


def load_library():
    global _lib
    if _lib is not None:
        return _lib
    if sys.platform == "win32":
        root = os.environ.get("SystemRoot", r"C:\Windows")
        path = os.path.join(root, "System32", "Npcap", "wpcap.dll")
        if not os.path.exists(path):
            raise OSError("Npcap is required on Windows: https://npcap.com")
    else:
        path = ctypes.util.find_library("pcap")
        if path is None:
            raise OSError("libpcap not found")
    lib = ctypes.CDLL(path)

    handle, text, integer = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int
    lib.pcap_create.argtypes = [text, text]
    lib.pcap_create.restype = handle
    for name in ("snaplen", "promisc", "timeout", "immediate_mode"):
        getattr(lib, "pcap_set_" + name).argtypes = [handle, integer]
    lib.pcap_activate.argtypes = [handle]
    lib.pcap_setnonblock.argtypes = [handle, integer, text]
    lib.pcap_compile.argtypes = [
        handle,
        ctypes.POINTER(_BpfProgram),
        text,
        integer,
        ctypes.c_uint32,
    ]
    lib.pcap_setfilter.argtypes = [handle, ctypes.POINTER(_BpfProgram)]
    lib.pcap_freecode.argtypes = [ctypes.POINTER(_BpfProgram)]
    lib.pcap_freecode.restype = None
    lib.pcap_next_ex.argtypes = [
        handle,
        ctypes.POINTER(ctypes.POINTER(_PacketHeader)),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    lib.pcap_sendpacket.argtypes = [handle, text, integer]
    lib.pcap_geterr.argtypes = [handle]
    lib.pcap_geterr.restype = text
    lib.pcap_close.argtypes = [handle]
    lib.pcap_close.restype = None
    _lib = lib
    return lib


def device_name(interface):
    """Npcap device of a Windows interface name such as ``Ethernet``"""
    import winreg

    network = (
        r"SYSTEM\CurrentControlSet\Control\Network"
        r"\{4D36E972-E325-11CE-BFC1-08002BE10318}"
    )
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, network) as adapters:
        for i in range(winreg.QueryInfoKey(adapters)[0]):
            guid = winreg.EnumKey(adapters, i)
            try:
                with winreg.OpenKey(adapters, guid + r"\Connection") as connection:
                    name = winreg.QueryValueEx(connection, "Name")[0]
            except OSError:
                continue
            if name == interface:
                return r"\Device\NPF_" + guid
    raise ValueError(f"Interface '{interface}' not found")


def build_filter(protocol, mac):
    # Unlike AF_PACKET, pcap also captures the frames we send.
    not_ours = "not ether src " + ":".join(f"{b:02x}" for b in mac)
    if protocol == ETH_P_ALL:
        return not_ours
    return f"ether[12:2] = {protocol} and {not_ours}"


class PcapSocket:
    """The subset of :class:`socket.socket` that RawSocket and the servers need."""

    def __init__(self, device, protocol, mac, sleep=time.sleep):
        self._args = (device, protocol, mac, sleep)
        self._sleep = sleep
        self._timeout = None
        self._lock = threading.Lock()
        self._lib = load_library()
        errbuf = ctypes.create_string_buffer(ERRBUF_SIZE)
        self._handle = self._lib.pcap_create(device.encode("utf-8"), errbuf)
        if not self._handle:
            raise OSError(errbuf.value.decode(errors="replace"))
        try:
            self._open(build_filter(protocol, mac), errbuf)
        except Exception:
            self.close()
            raise

    def _open(self, expression, errbuf):
        lib, handle = self._lib, self._handle
        lib.pcap_set_snaplen(handle, SNAPLEN)
        lib.pcap_set_promisc(handle, 0)
        lib.pcap_set_timeout(handle, 1)
        lib.pcap_set_immediate_mode(handle, 1)
        # Positive values are only warnings.
        status = lib.pcap_activate(handle)
        if status < 0:
            raise OSError(self._error() or f"pcap_activate failed ({status})")
        program = _BpfProgram()
        self._check(
            lib.pcap_compile(handle, program, expression.encode(), 1, NETMASK_UNKNOWN)
        )
        try:
            self._check(lib.pcap_setfilter(handle, program))
        finally:
            lib.pcap_freecode(program)
        if lib.pcap_setnonblock(handle, 1, errbuf) < 0:
            raise OSError(errbuf.value.decode(errors="replace"))

    def _error(self):
        return self._lib.pcap_geterr(self._handle).decode(errors="replace")

    def _check(self, status):
        if status < 0:
            raise OSError(self._error())

    def _require_open(self):
        if self._handle is None:
            raise OSError("The socket is closed")

    def _read(self, bufsize):
        header = ctypes.POINTER(_PacketHeader)()
        data = ctypes.c_void_p()
        with self._lock:
            self._require_open()
            status = self._lib.pcap_next_ex(self._handle, header, data)
            self._check(status)
            if status == 0:
                return None
            return ctypes.string_at(data, min(header.contents.caplen, bufsize))

    def recv(self, bufsize):
        deadline = None
        if self._timeout is not None:
            deadline = time.monotonic() + self._timeout
        while True:
            frame = self._read(bufsize)
            if frame is not None:
                return frame
            if deadline is not None and time.monotonic() >= deadline:
                raise socket.timeout("timed out")
            self._sleep(POLL_DELAY)

    def send(self, data):
        with self._lock:
            self._require_open()
            self._check(self._lib.pcap_sendpacket(self._handle, bytes(data), len(data)))
        return len(data)

    def settimeout(self, timeout):
        self._timeout = timeout

    def gettimeout(self):
        return self._timeout

    def fileno(self):
        """-1 once closed, like a socket. There is no usable descriptor otherwise."""
        return -1 if self._handle is None else 0

    def dup(self):
        copy = PcapSocket(*self._args)
        copy.settimeout(self._timeout)
        return copy

    def close(self):
        with self._lock:
            if self._handle is not None:
                self._lib.pcap_close(self._handle)
                self._handle = None

    def __del__(self):
        if getattr(self, "_handle", None) is not None:
            self.close()
