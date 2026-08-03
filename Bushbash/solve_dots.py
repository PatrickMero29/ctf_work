import itertools
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

parts = ["29F0","B7A8","F02E","3468","1057","2DC8","2358","029F"]

with open("prayer.enc","rb") as f:
    ct = f.read()

def try_key(key_hex):
    key = bytes.fromhex(key_hex)
    d = Cipher(algorithms.AES(key), modes.ECB()).decryptor()
    pt = d.update(ct) + d.finalize()
    padlen = pt[-1]
    if 1 <= padlen <= 16 and pt[-padlen:] == bytes([padlen])*padlen:
        unpadded = pt[:-padlen]
        printable = sum(1 for b in unpadded if 32 <= b < 127 or b in (9,10,13))
        ratio = printable/len(unpadded) if unpadded else 0
        return unpadded, ratio
    return None, 0

found = []
count = 0
for perm in itertools.permutations(parts):
    count += 1
    key_hex = "".join(perm)
    unpadded, ratio = try_key(key_hex)
    if unpadded is not None and ratio > 0.9:
        found.append((ratio, perm, unpadded))

print("total permutations tried:", count)
print("candidates with valid padding + mostly printable:", len(found))
for ratio, perm, unpadded in sorted(found, key=lambda x:-x[0])[:10]:
    print(ratio, perm)
    print(unpadded[:200])
    print("---")