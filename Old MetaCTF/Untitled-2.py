from z3 import *

# Step 1: Known values
fx_mod_p = 318500071 # obtained from previous step
x_val = 40204932636
modulus = 569663477

# Step 2: Setup symbolic coefficients
a0 = BitVecVal(0, 64)  # We'll brute this manually
a1, a2, a3, a4 = BitVecs("a1 a2 a3 a4", 64)

# Brute a0
for guess in range(0, 1 << 32):
    a0 = BitVecVal(guess, 64)

    fx_expr = a0 + a1*x_val + a2*x_val**2 + a3*x_val**3 + a4*x_val**4
    s = Solver()
    s.add(fx_expr % modulus == fx_mod_p)

    if s.check() == sat:
        # Likely correct secret
        print("Found possible a0:", guess)
        try:
            print("Decoded flag:", bytes.fromhex(hex(guess)[2:]))
        except:
            pass
        break