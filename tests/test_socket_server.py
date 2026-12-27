import logging
import socket
import threading
import time
import warnings

import gevent
import gevent.socket
import pytest

import rawsocketpy.socket
from rawsocketpy import (
    RawAsyncServer,
    RawAsyncServerCallback,
    RawRequestHandler,
    RawServer,
    RawServerCallback,
    RawSocket,
    get_hw,
)
from rawsocketpy.asyncserver import AsyncRawSocket

if not hasattr(socket, "AF_UNIX"):
    pytest.skip("needs datagram socketpairs", allow_module_level=True)

PROTOCOL = 0xEEFA


@pytest.fixture
def pair(monkeypatch):
    """A RawSocket, and the plain socket the next server created will use."""
    left, right = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    create = RawSocket.sock_create.__func__

    def sock_create(cls, interface, protocol, sock=None):
        if sock is None and cls is AsyncRawSocket:
            sock = gevent.socket.socket(fileno=right.dup().detach())
        return create(cls, interface, protocol, sock or right.dup())

    monkeypatch.setattr(RawSocket, "sock_create", classmethod(sock_create))
    with left, right:
        yield RawSocket("lo", PROTOCOL, left), RawSocket("lo", PROTOCOL, right)


def test_large_frame_is_not_truncated(pair):
    pair[0].send(b"x" * 9000)
    assert pair[1].recv().data == b"x" * 9000


@pytest.mark.parametrize(
    "fields", [{"dest": b"\1\2"}, {"dest": b"1234567"}, {"ethertype": b"\1"}]
)
def test_send_rejects_malformed_header(pair, fields):
    with pytest.raises(ValueError):
        pair[0].send("x", **fields)


def test_protocol_range(pair):
    assert RawSocket("lo", 0xFFFF, pair[0].sock).ethertype == "\xff\xff"
    for protocol in (-1, 0x10000):
        with pytest.raises(ValueError):
            RawSocket("lo", protocol, pair[0].sock)


def test_socket_only_subscribes_once_bound(monkeypatch):
    calls = []

    class FakeSocket:
        def __init__(self, family, kind, protocol):
            calls.append(protocol)

        def bind(self, address):
            calls.append(address)

    monkeypatch.setattr(RawSocket, "socket_class", FakeSocket)
    RawSocket.sock_create("lo", PROTOCOL)
    assert calls == [0, ("lo", PROTOCOL)]


def test_get_hw_closes_its_socket():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert len(get_hw("lo")) == 6


@pytest.mark.parametrize("close", [False, True])
def test_stop_ends_an_idle_server(pair, close):
    server = RawServer("lo", PROTOCOL, RawRequestHandler)
    server.poll_interval = 0.05
    thread = threading.Thread(target=server.spin, daemon=True)
    thread.start()
    time.sleep(0.02)
    server.close() if close else server.stop()
    thread.join(2)
    assert not thread.is_alive()


def test_handler_error_is_logged_and_server_survives(pair, caplog):
    seen = []

    class Handler(RawRequestHandler):
        def handle(self):
            seen.append(self.server.socket.sock.gettimeout())
            if len(seen) == 2:
                self.server.stop()
            raise RuntimeError("boom")

        def finish(self):
            raise RuntimeError("finish")

    pair[0].send("1")
    pair[0].send("2")
    RawServer("lo", PROTOCOL, Handler).spin()
    assert seen == [None, None]
    assert [r.levelno for r in caplog.records] == [logging.ERROR] * 2
    assert "boom" in caplog.text


@pytest.mark.parametrize("cls", [RawServerCallback, RawAsyncServerCallback])
def test_callback_error_is_logged_and_server_survives(pair, caplog, cls):
    seen = []

    def callback(handler, server):
        seen.append(handler.packet.data)
        if len(seen) == 2:
            server.stop()
        raise RuntimeError("boom")

    pair[0].send("1")
    pair[0].send("2")
    server = cls("lo", PROTOCOL, RawRequestHandler, callback)
    server.poll_interval = 0.05
    server.spin()
    assert seen == [b"1", b"2"]
    assert caplog.text.count("RuntimeError: boom") == 2


def test_async_handlers_overlap_up_to_the_pool_size(pair):
    running, peak, done = [], [], []

    class Handler(RawRequestHandler):
        def handle(self):
            running.append(self)
            peak.append(len(running))
            gevent.sleep(0.05)
            running.remove(self)
            done.append(self)
            if len(done) == 4:
                self.server.stop()

    for _ in range(4):
        pair[0].send("x")
    server = RawAsyncServer("lo", PROTOCOL, Handler, pool_size=2)
    server.poll_interval = 0.05
    server.spin()
    assert len(done) == 4
    assert max(peak) == 2


def test_async_servers_do_not_share_their_pool(pair):
    servers = [RawAsyncServer("lo", PROTOCOL, RawRequestHandler) for _ in range(2)]
    assert servers[0].pool is not servers[1].pool


def test_windows_uses_pcap(monkeypatch):
    monkeypatch.setattr(rawsocketpy.socket.sys, "platform", "win32")
    monkeypatch.setattr(rawsocketpy.socket, "device_name", lambda name: "dev-" + name)
    monkeypatch.setattr(rawsocketpy.socket, "PcapSocket", lambda *args: args)
    device, protocol, mac, _ = RawSocket.sock_create("lo", PROTOCOL)
    assert (device, protocol, len(mac)) == ("dev-lo", PROTOCOL, 6)
