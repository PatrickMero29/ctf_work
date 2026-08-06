from Crypto.Cipher import DES
import string

# ciphertext given in challenge
ct = b"E\xd7\xb7\x02\xa2\x10\x957K\xd6\xd7\xeb#\x8d\xe3x\xf5\xb2\xd6D8\xb9\xc0I\xa7=7`\xda\x8a 1\x13\xd0r\xdb\n\xa8\xcb\xab\x0c,r\x14\xdb\x84\xc0C\xa0\xbf\xc9nBL\x9d\xc8\xa6\xd3\xf8Q\x16\xea\xef\x16"

# --- helpers ---

def try_des(mode_ctor, key, data, iv=None):
    try:
        if iv is not None:
            pt = mode_ctor(key, iv=iv).decrypt(data)
        else:
            pt = mode_ctor(key).decrypt(data)
        s = pt.decode('utf-8', 'ignore')
        score = sum(ch in string.printable for ch in s) / max(1, len(s))
        return s, score
    except Exception:
        return None, 0

def des_modes():
    return {
        'ECB': lambda k, iv=None: DES.new(k, DES.MODE_ECB),
        'CBC': lambda k, iv=None: DES.new(k, DES.MODE_CBC, iv=iv),
        'CFB': lambda k, iv=None: DES.new(k, DES.MODE_CFB, iv=iv, segment_size=64),
        'OFB': lambda k, iv=None: DES.new(k, DES.MODE_OFB, iv=iv),
    }

def gen_keys_from_ascii(words):
    for w in words:
        b = w.encode()
        # exact padded form
        yield (b + b'\x00' * 8)[:8]
        # all contiguous 8-char windows
        if len(b) >= 8:
            for i in range(len(b) - 7):
                yield b[i:i+8]

def gen_simple_ivs():
    for y in [b'\x00'*8, b'\x01'*8, b'\xff'*8]:
        yield y

# --- candidate words ---
words = [
    'PCTF{', 'PCTF', 'round', 'triple'
]

# --- brute loop ---
modes = des_modes()
for name, ctor in modes.items():
    for k in gen_keys_from_ascii(words):
        if name == 'ECB':
            s, score = try_des(ctor, k, ct)
            if s and score > 0.7:
                print(f"[{name}] key={k} :: {repr(s)}")
        else:
            # normal IV guesses
            for iv in gen_simple_ivs():
                s, score = try_des(ctor, k, ct, iv)
                if s and score > 0.7:
                    print(f"[{name}] key={k} iv={iv} :: {repr(s)}")

            # also test "first block as IV"
            iv, data = ct[:8], ct[8:]
            s, score = try_des(ctor, k, data, iv)
            if s and score > 0.7:
                print(f"[{name}-1stBlkIV] key={k} iv={iv} :: {repr(s)}")