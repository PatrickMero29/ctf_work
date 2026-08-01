#!/usr/bin/env python3
"""
Vulnerability
-------------
The server encrypts/decrypts every 80-byte message with AES-CBC using a
FIXED key/IV (get_cipher() re-opens the same key+iv files every time).
The 64-byte plaintext is laid out as:

    offset  0:8    -> transaction id  (t)
    offset  8:16   -> requested count (n, big-endian uint64)
    offset 16:32   -> user id         (u)
    offset 32:64   -> integrity check (i)   [must equal the hardcoded CHECK]

...followed by one full block of PKCS7 padding (0x10 * 16), so the
ciphertext is exactly 5 AES blocks = 80 bytes:

    C0 (encrypts P0 = t||n)   using IV
    C1 (encrypts P1 = u)      using C0
    C2 (encrypts P2 = i[0:16])using C1
    C3 (encrypts P3 = i[16:])using C2
    C4 (encrypts padding)     using C3

CBC decryption:  P_k = D(C_k) XOR C_{k-1}

Because P1 (the user id block) is produced by XOR-ing D(C1) with the
*previous* ciphertext block C0, we can flip C0 by some delta and the
u-field changes by exactly that same delta -- with NO knowledge of the
key. The collateral damage is that P0 (t||n) gets scrambled into an
unrelated pseudo-random block, but that's fine: n is then just some
essentially-random 64-bit number, and the check "u == PREMIUM_USER and
n > 5" only forbids large n for NON-premium users. Once u becomes
PREMIUM_USER, any n is accepted and gets added to the running
strawberry_count -- and a random 64-bit value is astronomically likely
to push the total straight past 2**32, printing the flag.

We only need to learn the CURRENT value of the u-field of message.ct so
we can compute delta = old_u XOR PREMIUM_USER. Conveniently, the server
prints "user ID: <bytes>" (via parse_request) for every message BEFORE
it checks the integrity field, and that print goes out over the same
socket -- a built-in leak.

The i-field (blocks C2/C3, i.e. the CHECK bytes) and the padding block
(C4) are never touched, so as long as message.ct is itself a legitimate
message (integrity check already valid) our forged message stays valid
too -- only the u block changes, precisely to PREMIUM_USER.

Plan
----
1. Connect, send message.ct unmodified.
2. Parse the printed "user ID: b'...'" line to recover the current u.
3. delta = old_u XOR PREMIUM_USER
4. forged = (C0 XOR delta) || C1 || C2 || C3 || C4
5. Send `forged` on the SAME connection (strawberry_count persists for
   the life of the connection) as many times as needed until the total
   exceeds 2**32 and the server prints the flag.

Comments and write-up via Claude
"""

import socket
import sys
import ast
import re
import time

HOST = "34.40.133.67"
PORT = 6001

CHECK = (b'\x89\x1fr\xd8\x90\xb2\x91\x1c\xfb\x98t\x01s\xd2J\xbf'
         b'\xe5\xe4\x80\x07\xcfQz\xad-\xea\x80\xdc(\x90Z\xdf')
PREMIUM_USER = b"\x00\x00\x00\x00\x024\xf9\x23d\x3a\x95\x20\xefv'\x77"

MSG_SIZE = 80


def recvall_for(sock, seconds=4.0):
    """Grab whatever the server sends for a little while (it uses
    sleep() between prints, so we can't just do a single recv)."""
    sock.settimeout(0.5)
    chunks = []
    end = time.time() + seconds
    while time.time() < end:
        try:
            data = sock.recv(4096)
            if not data:
                break
            chunks.append(data)
        except socket.timeout:
            continue
    return b"".join(chunks)


def extract_user_id(blob):
    text = blob.decode("latin-1")
    m = re.search(r"user ID:\s*(b'.*?')\r?\n", text)
    if not m:
        m = re.search(r'user ID:\s*(b".*?")\r?\n', text)
    if not m:
        raise RuntimeError(f"could not find user ID in server output:\n{text}")
    literal = m.group(1)
    u = ast.literal_eval(literal)
    if isinstance(u, str):
        u = u.encode("latin-1")
    return u


def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def main():
    with open("message.ct", "rb") as f:
        ct = f.read()
    assert len(ct) == MSG_SIZE, f"expected {MSG_SIZE} bytes, got {len(ct)}"

    blocks = [ct[i:i + 16] for i in range(0, MSG_SIZE, 16)]
    C0, C1, C2, C3, C4 = blocks

    s = socket.create_connection((HOST, PORT), timeout=10)

    print("[*] sending original message.ct to leak the current user id ...")
    s.sendall(ct)
    leak = recvall_for(s, seconds=5.0)
    print(leak.decode("latin-1", errors="replace"))

    old_u = extract_user_id(leak)
    print(f"[*] leaked user id : {old_u.hex()}")
    print(f"[*] premium user id: {PREMIUM_USER.hex()}")

    delta = xor(old_u, PREMIUM_USER)
    new_C0 = xor(C0, delta)

    forged = new_C0 + C1 + C2 + C3 + C4
    assert len(forged) == MSG_SIZE

    print("[*] forged ciphertext:", forged.hex())

    flag_found = False
    for attempt in range(1, 6):
        print(f"[*] sending forged (premium) request, attempt {attempt} ...")
        s.sendall(forged)
        out = recvall_for(s, seconds=5.0)
        print(out.decode("latin-1", errors="replace"))
        if "STOP STEALING" in out.decode("latin-1", errors="replace"):
            print("[-] integrity check failed on the base message.ct itself -- "
                  "this ciphertext isn't valid, can't proceed with this attack.")
            break
        if "flag" in out.decode("latin-1", errors="replace").lower() or \
           "{" in out.decode("latin-1", errors="replace"):
            flag_found = True
            break

    if not flag_found:
        print("[*] no flag yet, trying a few more times in case n was small ...")
        for attempt in range(6, 16):
            s.sendall(forged)
            out = recvall_for(s, seconds=5.0)
            print(out.decode("latin-1", errors="replace"))
            if "{" in out.decode("latin-1", errors="replace"):
                flag_found = True
                break

    s.close()
    if not flag_found:
        print("[-] did not observe a flag in the output above -- inspect the "
              "transcript printed and adjust as needed.")


if __name__ == "__main__":
    main()