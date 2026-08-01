#!/usr/bin/env python3

with open("flag.enc", "rb") as f:
    ciphertext = f.read()

# The perfectly sized 8-byte key
real_key = b":;\xeb\xb3\x19\x91H\x18"

# Decrypt the entire flag
decrypted = bytes(byte ^ real_key[i % len(real_key)] for i, byte in enumerate(ciphertext))
print(f"\nDecrypted Flag: {decrypted.decode(errors='ignore')}")