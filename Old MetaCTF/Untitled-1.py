from pwn import *
from collections import Counter

# Step 1: Connect
conn = remote("kubenode.mctf.io", 31007)

# Read the public prime p
line = conn.recvline_contains(b'Public Parameter')
p = int(line.decode().strip().split(': ')[1])
print(f"Modulus p = {p}")

# Step 2: Ask for 30 noisy shares
conn.sendlineafter(b'Share (yes/no) > ', b'yes')
conn.sendlineafter(b'Amount > ', b'30')

# Step 3: Get the share output
line = conn.recvline_contains(b'(').decode()
x_val, y_list = eval(line.strip())
print(f"x = {x_val}")

# Step 4: Reduce y-values mod p
modded = [y % p for y in y_list]

# Step 5: Count frequency to find most common f(x) mod p
counts = Counter(modded)
fx_mod_p, _ = counts.most_common(1)[0]
print(f"Most likely f(x) % p = {fx_mod_p}")
