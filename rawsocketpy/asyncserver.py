import gevent
import gevent.socket
from gevent.pool import Pool

from .server import RawServer, RawServerCallback
from .socket import RawSocket


class AsyncRawSocket(RawSocket):
    """RawSocket that yields to the other greenlets while it waits."""

    socket_class = gevent.socket.socket
    sleep = staticmethod(gevent.sleep)


class RawAsyncServer(RawServer):
    """
    Preferred server instead of RawServer.
    Async server using :class:`gevent.Greenlet` in a :class:`gevent.pool.Pool` to allow asynchronous calls.

    This will ensure you are not losing data because the handler is too long.

    Only the server socket is cooperative. If your handlers block (``time.sleep``, sockets...),
    use the gevent equivalents or call ``gevent.monkey.patch_all()`` first thing in your program.
    """

    socket_class = AsyncRawSocket

    def __init__(self, interface, protocol, RequestHandlerClass, pool_size=1000):
        """
        :param pool_size: Maximum number of handlers running at once. When reached, the server stops reading until one finishes.
        :type pool_size: int
        """
        self.pool = Pool(pool_size)
        super().__init__(interface, protocol, RequestHandlerClass)

    def handle_handler(self, handler):
        """Run ``handler.run()`` in a Greenlet of the pool.

        :param handler: The RawRequestHandler provided in the constructor
        :type handler: RawRequestHandler"""
        self.pool.spawn(handler.run)

    def spin(self):
        """Loops until :meth:`stop` is called, then waits for the running handlers."""
        super().spin()
        self.pool.join()


class RawAsyncServerCallback(RawServerCallback, RawAsyncServer):
    """
    Async server running a centralized callback in a :class:`gevent.Greenlet` for each packet.
    """

    def __init__(
        self, interface, protocol, RequestHandlerClass, callback, pool_size=1000
    ):
        """
        :param callback: function called with (handler, server)
        :type callback: function
        """
        super().__init__(interface, protocol, RequestHandlerClass, callback)
        self.pool = Pool(pool_size)

    def handle_handler(self, handler):
        """Run ``self.callback(handler, self)`` in a Greenlet of the pool.

        :param handler: The RawRequestHandler provided in the constructor
        :type handler: RawRequestHandler"""
        self.pool.spawn(super().handle_handler, handler)
