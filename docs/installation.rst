Installation
=======================================

.. code-block:: bash

    git clone https://github.com/AlexisTM/rawsocket_python
    cd rawsocket_python
    sudo python -m pip install .

    # for development
    sudo python -m pip install -e .


`gevent` is an optional dependency that allows concurrency for the RawServer.

You can install it using:

.. code-block:: bash

   sudo python -m pip install ".[gevent]"

On Windows, `Npcap <https://npcap.com>`_ has to be installed too.
