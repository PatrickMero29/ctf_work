#!/usr/bin/env python3
import itertools
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

# Replace these with the 8 hex codes from the Pleiades cluster in dots.png
hex_codes = ["1111", "2222", "3333", "4444", "5555", "6666", "7777", "8888"]

with open("prayer.enc", "rb") as f:
    ciphertext = f.read()

print("Brute-forcing permutations...")

for p in itertools.permutations(hex_codes):
    keyRaw = "".join(p)
    key = bytes.fromhex(keyRaw)
    cipher = AES.new(key, AES.MODE_ECB)
    
    try:
        plaintext = unpad(cipher.decrypt(ciphertext), AES.block_size)
        # Assuming the flag or plaintext contains readable English text
        if b"flag" in plaintext or b"{" in plaintext:
            print("\n[+] Decryption Successful!")
            print(f"[+] Correct Key Order: {keyRaw}")
            print(f"[+] Payload: {plaintext.decode('utf-8', errors='ignore')}")
            break
    except ValueError:
        # Incorrect padding means incorrect key order
        pass