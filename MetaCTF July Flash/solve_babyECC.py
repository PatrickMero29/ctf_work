#!/usr/bin/env python3
"""
Solver for babyECC -- TLS version (no pwntools needed).

Usage:
    pip install ecdsa pycryptodome
    python3 solve_babyECC.py ba31edf445e77d91.live.sbhost.io 1337

Claude used for quick writeups and comments
"""
import sys
import ssl
import socket
import time
import random
import ecdsa
from Crypto.Util.number import long_to_bytes

HOST = sys.argv[1] if len(sys.argv) > 1 else 'ba31edf445e77d91.live.sbhost.io'
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1337

gen = ecdsa.SECP256k1.generator
order = gen.order()
curve_p = ecdsa.SECP256k1.curve.p()


def recvline(sock, buf=b''):
    while b'\n' not in buf:
        chunk = sock.recv(4096)
        if not chunk:
            break
        buf += chunk
    if b'\n' in buf:
        line, rest = buf.split(b'\n', 1)
        return line, rest
    return buf, b''


class LineReader:
    def __init__(self, sock):
        self.sock = sock
        self.buf = b''

    def readline(self):
        while b'\n' not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            self.buf += chunk
        if b'\n' in self.buf:
            line, self.buf = self.buf.split(b'\n', 1)
            return line
        line, self.buf = self.buf, b''
        return line

    def read_until(self, marker):
        while marker not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                break
            self.buf += chunk
        idx = self.buf.find(marker)
        if idx == -1:
            data, self.buf = self.buf, b''
            return data
        data = self.buf[:idx + len(marker)]
        self.buf = self.buf[idx + len(marker):]
        return data


print(f'[*] Connecting to {HOST}:{PORT} over TLS...')
ctx = ssl.create_default_context()
ctx.check_hostname = True

raw_sock = socket.create_connection((HOST, PORT), timeout=15)
sock = ctx.wrap_socket(raw_sock, server_hostname=HOST)
print('[+] TLS connection established.')

t_connect = time.time()

reader = LineReader(sock)

# Drain banner until first prompt
reader.read_until(b'option > ')
print('[+] Got first prompt, requesting pubkey (option 1)')

sock.sendall(b'1\n')
line = reader.readline().decode(errors='replace').strip()
print(f'[raw] {line}')
# dG = (x,y)
inside = line.split('(', 1)[1].rsplit(')', 1)[0]
x_str, y_str = inside.split(',')
x, y = int(x_str), int(y_str)
print(f'[+] pubkey = ({x}, {y})')

on_curve = (y * y - (x ** 3 + 7)) % curve_p == 0
print(f'[+] point on curve? {on_curve}')
if not on_curve:
    print('[-] WARNING: pubkey point not on curve, parsing likely wrong. Aborting.')
    sock.close()
    sys.exit(1)

pub_point = ecdsa.ellipticcurve.Point(ecdsa.SECP256k1.curve, x, y)

reader.read_until(b'option > ')
print('[+] Requesting signed message (option 2)')
sock.sendall(b'2\n')
reader.read_until(b'msg > ')
sock.sendall(b'a\n')
t_query = time.time()

msg_line = reader.readline().decode(errors='replace').strip()
print(f'[raw] {msg_line}')
m = int(msg_line.split('=')[1].strip())

rs_line = reader.readline().decode(errors='replace').strip()
print(f'[raw] {rs_line}')
inside = rs_line.split('(', 1)[1].rsplit(')', 1)[0]
r_str, s_str = inside.split(',')
r, s = int(r_str), int(s_str)

print(f'[+] msg = {m}')
print(f'[+] r,s = ({r}, {s})')

sock.close()

# Brute force the time.time()-based seed
found = False
WINDOW_BEFORE = 180
WINDOW_AFTER = 15

base = int(t_connect)
for delta in range(-WINDOW_BEFORE, WINDOW_AFTER):
    seed = base + delta
    random.seed(seed)
    nonce = random.getrandbits(255)
    try:
        r_inv = pow(r, -1, order)
    except ValueError:
        continue
    d_candidate = ((s * nonce - m) * r_inv) % order
    if d_candidate == 0 or d_candidate >= order:
        continue
    check_point = d_candidate * gen
    if check_point.x() == pub_point.x() and check_point.y() == pub_point.y():
        print(f'[+] FOUND seed={seed} (delta={delta})')
        print(f'[+] private key d = {d_candidate}')
        flag_bytes = long_to_bytes(d_candidate)
        print(f'[+] FLAG = MetaCTF{{{flag_bytes.decode(errors="replace")}}}')
        found = True
        break

if not found:
    print('[-] Not found in window -- widen WINDOW_BEFORE/WINDOW_AFTER and retry.')
    print('[-] (Also double check msg/r/s were parsed correctly above.)')

"""
Result:
python3 solve_heaps.py e5fb4ea59fc9e96d.live.sbhost.io 1337
[x] Opening connection to e5fb4ea59fc9e96d.live.sbhost.io on port 1337
[x] Opening connection to e5fb4ea59fc9e96d.live.sbhost.io on port 1337: Trying 54.158.74.156
[+] Opening connection to e5fb4ea59fc9e96d.live.sbhost.io on port 1337: Done
[x] Receiving all data
[x] Receiving all data: 0B
[x] Receiving all data: 83B
[x] Receiving all data: 118B
[+] Receiving all data: Done (118B)
[*] Closed connection to e5fb4ea59fc9e96d.live.sbhost.io port 1337
Logged: AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAv@SkillBit{r3t2w1n_m0r3_l1k3_r3t2fun}
"""