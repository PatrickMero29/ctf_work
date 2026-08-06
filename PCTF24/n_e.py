from Crypto.PublicKey import RSA
import time
import random
from Crypto.Util.number import getPrime
from math import gcd
from Crypto.Util.number import inverse
from Crypto.Cipher import PKCS1_OAEP
import base64

with open('public_key.pem', 'r') as f:
    public_key = RSA.import_key(f.read())

n = public_key.n
e = public_key.e

print(f'n = {n}')
print(f'e = {e}')

current_time = int(time.time()) 

for t in range(current_time - 86400 * 14, current_time + 1): 
    random.seed(t)
    
    p = getPrime(512, random.randbytes)
    q = getPrime(512, random.randbytes)
    print(p, q, end='\n')
  
    if p * q == n:
        print(f'p: {p}')
        print(f'q: {q}')
        break
    else:   
        print("Failed to find matching p and q.")
        exit(1)

phi = (p - 1) * (q - 1)
d = inverse(e, phi)  

print(f'Private exponent: {d}')

private_key = RSA.construct((n, e, d, p, q))

with open('flag.enc', 'rb') as f:
    encrypted_data = f.read()

cipher = PKCS1_OAEP.new(private_key)
decrypted_message = cipher.decrypt(encrypted_data)

print(f'pctf: {decrypted_message.decode()}')