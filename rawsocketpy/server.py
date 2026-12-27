import logging
import socket

from .socket import RawSocket

logger = logging.getLogger(__name__)


class RawServer:
    """A **Blocking** base server implementation of a server on top of the RawSocket.
    It waits for data, encapsulate the data in the RequestHandlerClass provided and blocks until the RequestHandlerClass run() function finishes.

    :note: packet = recv()
           -> RequestHandlerClass(packet)
           -> RequestHandlerClass.run()
           -> loop
    """

    socket_class = RawSocket
    poll_interval = 0.5
    """:description: Longest time, in seconds, :meth:`spin` takes to notice :meth:`stop` when no packet arrives"""

    def __init__(self, interface, protocol, RequestHandlerClass):
        """

        :param interface: interface to be used.
        :type interface: str
        :param protocol: Ethernet II protocol, RawSocket [1536-65535]
        :type protocol: int
        :param RequestHandlerClass: The class that will handle the requests
        :type RequestHandlerClass: RawRequestHandler
        """
        self.RequestHandlerClass = RequestHandlerClass
        self.socket = self.socket_class(interface, protocol)
        self.recv = self.socket.recv
        self.running = False

    def spin_once(self):
        """Handles the next message"""
        self._dispatch(self.recv())

    def _dispatch(self, packet):
        self.handle_handler(self.RequestHandlerClass(packet, self))

    def _poll(self):
        """Next packet, or None if there is none yet"""
        sock = self.socket.sock
        if sock.gettimeout() is not None:
            return self.recv()
        sock.settimeout(self.poll_interval)
        try:
            return self.recv()
        except socket.timeout:
            return None
        finally:
            # Handlers may use the socket too, don't leave them our timeout.
            if sock.fileno() != -1:
                sock.settimeout(None)

    def handle_handler(self, handler):
        """Manage the handler, can be overwritten"""
        handler.run()

    def spin(self):
        """Loops until :meth:`stop` is called (from a Request Handler or another thread/coroutine)"""
        self.running = True
        try:
            while self.running:
                try:
                    packet = self._poll()
                except OSError:
                    if self.running:
                        raise
                    break
                if packet is not None:
                    self._dispatch(packet)
        finally:
            self.running = False

    def stop(self):
        """Ask :meth:`spin` to return"""
        self.running = False

    def close(self):
        """Stop the server and close its socket"""
        self.stop()
        self.socket.close()


class RawServerCallback(RawServer):
    """A blocking server implementation that uses a centralized callback. This is useful for a stateful server.

    :note: packet = recv()
           -> RequestHandlerClass(packet, self)
           -> callback(RequestHandlerClass, self)
           -> loop
    """

    def __init__(self, interface, protocol, RequestHandlerClass, callback):
        """
        :param interface: interface to be used.
        :type interface: str
        :param protocol: Ethernet II protocol, RawSocket [1536-65535]
        :type protocol: int
        :param RequestHandlerClass: The class that will handle the requests
        :type RequestHandlerClass: RawRequestHandler
        :param callback: callback to be used.
        :type callback: function
        """
        self.callback = callback
        super().__init__(interface, protocol, RequestHandlerClass)

    def handle_handler(self, handler):
        """
        Overwritten: Calls callback(handler, self) instead. Exceptions are logged.
        """
        try:
            self.callback(handler, self)
        except Exception:
            logger.exception("Error in the server callback")


class RawRequestHandler:
    """The class that handles the request.
    It has access to the packet and the server data.
    """

    def __init__(self, packet, server):
        self.packet = packet
        """:description: Packet received
        :type: RawPacket"""
        self.server = server
        """:description: Server from which the packet comes
        :type: RawServer"""

    def finish(self):
        """empty: To be **overwritten**"""
        pass

    def setup(self):
        """empty: To be **overwritten**"""
        pass

    def handle(self):
        """empty: To be **overwritten**"""
        pass

    def run(self):
        """Run the request handling process. Exceptions are logged:

        try:
            * self.setup()
            * self.handle()
        finally:
            * self.finish()
        """
        try:
            try:
                self.setup()
                self.handle()
            finally:
                self.finish()
        except Exception:
            logger.exception("Error in %s", type(self).__name__)
