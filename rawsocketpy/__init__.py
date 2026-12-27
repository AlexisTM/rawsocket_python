"""A Raw socket implementation allowing any ethernet type to be used/sniffed.

If gevent is available, two additional asynchronous server implementations are available: :class:`RawAsyncServer`, :class:`RawAsyncServerCallback`

.. moduleauthor:: Alexis Paques <alexis.paques@gmail.com>
"""

from .util import get_hw, protocol_to_ethertype, to_bytes, to_str
from .socket import RawSocket
from .packet import RawPacket
from .server import RawServer, RawRequestHandler, RawServerCallback

try:
    import gevent as _gevent
except ImportError:
    pass
else:
    from .asyncserver import RawAsyncServer, RawAsyncServerCallback
