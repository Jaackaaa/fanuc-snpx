import socket
import struct


class SNPX:
    def __init__(self, host, port=18245, timeout=4):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.seq = 1
        self.sock.sendall(bytes(56))
        self._recv(56)
        self.sock.sendall(self._header(8, 0x4F, 1))
        self._recv(56)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.sock.close()

    def _recv(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise IOError("robot closed connection")
            buf += chunk
        return buf

    def _next_seq(self):
        self.seq = (self.seq + 1) & 0xFF
        return self.seq

    def _header(self, msg_type, service, segment=0, addr=0, length=0):
        seq = self._next_seq()
        m = bytearray(56)
        m[0] = msg_type
        m[2] = seq
        m[9] = 1
        m[17] = 1
        m[30] = seq
        m[31] = 0xC0
        m[36] = 0x10
        m[37] = 0x0E
        m[40] = 1
        m[41] = 1
        m[42] = service
        m[43] = segment
        m[44:46] = struct.pack("<H", addr)
        m[46:48] = struct.pack("<H", length)
        return m

    def read_reg(self, n):
        self.sock.sendall(self._header(2, 0x04, 0x08, n - 1, 1))
        resp = self._recv(56)
        extra = resp[4] | resp[5] << 8
        data = self._recv(extra) if extra else resp[44:50]
        if resp[31] not in (0xD4, 0x94):
            raise IOError("read refused")
        return struct.unpack("<h", data[:2])[0]

    def write_reg(self, n, value):
        payload = struct.pack("<h", int(value))
        seq = self._next_seq()
        m = bytearray(56)
        m[0] = 2
        m[2] = seq
        m[4] = len(payload)
        m[9] = 2
        m[17] = 2
        m[30] = seq
        m[31] = 0x80
        m[36] = 0x10
        m[37] = 0x0E
        m[40] = 1
        m[41] = 1
        m[42] = 2
        m[48] = 1
        m[49] = 1
        m[50] = 0x07
        m[51] = 0x08
        m[52:54] = struct.pack("<H", n - 1)
        m[54:56] = struct.pack("<H", 1)
        self.sock.sendall(m + payload)
        resp = self._recv(56)
        if resp[31] != 0xD4:
            raise IOError("write refused")
