# RawSocketPy

[API Documentation](https://rawsocket-python.readthedocs.io/en/latest/api.html)

Raw socket is a layer 2 python library for communication using the MAC addresses only.

This allows you to create a custom made Ethernet/WiFi communication system which is **not** using IP nor TCP/UDP or to debug custom frames such as SERCOS III, Profibus, ARP, PTP, ...

Python versions tested (Python 2 users: stay on 0.4.0):

- [x] 3.9
- [x] 3.12
- [x] 3.13

OSes:

- [x] Linux 14.04
- [x] Linux 16.04
- [x] Linux 18.04
- [x] Linux 20.04

Experimental:

- [ ] Windows - Through [Npcap](https://npcap.com), which has to be installed. Use the interface name shown by `ipconfig`, such as `Ethernet`.

Not working on:

- [ ] Mac OSX - Due to implementation (can likely be made working)

**Pros:**

- Low level
- Not using TCP-UDP/IP
- Dead simple
- Can broadcast
- MTU of 1500
- Asynchronous server
- Stateful capability

**Cons:**

- Low level
- Not using TCP-UDP/IP
- No encryption
- No fragmentation
- **Requires root**
- MTU of 1500 (Ethernet frames)

## Installation

```bash
git clone https://github.com/AlexisTM/rawsocket_python
cd rawsocket_python
sudo python -m pip install .

# with the asynchronous servers
sudo python -m pip install ".[gevent]"
```

## Fast testing

On one computer:

```bash
sudo python -c "from rawsocketpy import RawSocket
sock = RawSocket('wlp2s0', 0xEEFA)
while True: print(sock.recv())"

# 12:34:56:78:9a:bc == 0xeefa => ff:ff:ff:ff:ff:ff - OK:
# Boo
```

On **the second computer** over the same router (or same network on Zerotier):

```bash
sudo python -c "from rawsocketpy import RawSocket; import time
sock = RawSocket('wlp2s0', 0xEEFA)
while True:
  sock.send('Boo')
  print('Boo has been sent')
  time.sleep(0.5)"
```

## In-depth

```python
from rawsocketpy import RawSocket

# 0xEEFA is the ethertype
# The most common are available here: https://en.wikipedia.org/wiki/EtherType
# The full official list is available here: https://regauth.standards.ieee.org/standards-ra-web/pub/view.html#registries
# Direct link: https://standards.ieee.org/develop/regauth/ethertype/eth.csv
# You can use whatever you want but using a already use type can have unexpected behaviour.
sock = RawSocket("wlp2s0", 0xEEFA)
sock.send("some data") # Broadcast "some data" with an ethertype of 0xEEFA
sock.send("personal data", dest="\xAA\xBB\xCC\xDD\xEE\xFF") # Send "personal data" to \xAA\xBB\xCC\xDD\xEE\xFF with an ether type of 0xEEFA
sock.send("other data", ethertype="\xEE\xFF") # Broadcast "other data" with an ether type of 0xEEFF
```

### Receiving

On another machine, you can run the following:

```python
from rawsocketpy import RawSocket, to_str

sock = RawSocket("wlp2s0", 0xEEFA)
packet = sock.recv()
# The type of packet is RawPacket() which allows pretty printing and unmarshal the raw data.

print(packet) # Pretty print
packet.dest   # b"\xFF\xFF\xFF\xFF\xFF\xFF"
packet.src    # b"\x12\x12\x12\x12\x12\x13"
packet.type   # b"\xEE\xFA"
packet.data   # b"some data"

print(to_str(packet.dest))     # Human readable MAC:  ff:ff:ff:ff:ff:ff
print(to_str(packet.type, "")) # Human readable type: eefa
```

## Stateless blocking Server

```python
from rawsocketpy import RawServer, RawRequestHandler
import time

class LongTaskTest(RawRequestHandler):
    def handle(self):
        time.sleep(1)
        print(self.packet)

    def finish(self):
        print("End")

    def setup(self):
        print("Begin")

def main():
    rs = RawServer("wlp2s0", 0xEEFA, LongTaskTest)
    rs.spin()

if __name__ == '__main__':
    main()
```

## Stateful Asynchronous server

Available **only** if **gevent** is installed. Importing `rawsocketpy` does not monkey patch anything (it did up to 0.4.0): do it yourself if your handlers block.

Call `server.stop()` from a handler or another thread to make `spin()` return.

```python
from gevent import monkey
monkey.patch_all() # makes time.sleep cooperative in the handlers

from rawsocketpy import RawRequestHandler, RawAsyncServerCallback
import time

def callback(handler, server):
    print("callback")
    handler.setup()
    handler.handle()
    handler.finish()


class LongTaskTest(RawRequestHandler):
    def handle(self):
        time.sleep(1)
        print(self.packet)

    def finish(self):
        print("End")

    def setup(self):
        print("Begin")

def main():
    rs = RawAsyncServerCallback("wlp2s0", 0xEEFA, LongTaskTest, callback)
    rs.spin()

if __name__ == '__main__':
    main()
```

## I want to contribue!!

You are free to contribue, the following capabilities are welcome:

- Testing on Windows
- MacOS compatibility
- More Python versions and OS tests
- Bring a major refactor ;)

## Credits

- Alexis PAQUES - [@AlexisTM](https://github.com/AlexisTM/)
