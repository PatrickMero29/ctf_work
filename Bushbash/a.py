from Cryptodome.Cipher import AES
from Cryptodome.Util.Padding import unpad
import itertools, time

ciphertext = open('prayer.enc', 'rb').read()
HEXCHARS = '0123456789ABCDEF'

def is_readable(pt):
    try:
        s = pt.decode('ascii')
    except UnicodeDecodeError:
        return False
    printable = sum(1 for c in s if c.isprintable())
    return printable / max(len(s), 1) > 0.9

def try_key(kh):
    key = bytes.fromhex(kh)
    cipher = AES.new(key, AES.MODE_ECB)
    try:
        return unpad(cipher.decrypt(ciphertext), AES.block_size)
    except Exception:
        return None

best = {
    'Alcyone': 'B7A8', 'Electra': '1057', 'Maia': 'F02E', 'Merope': '3468',
    'Taygete': '029F', 'Pleione': '29F0', 'Celaeno': '2DC8', 'Sterope': '2358',
}

orders = [
    ['Pleione','Alcyone','Maia','Merope','Taygete','Sterope','Celaeno','Electra'],
    ['Pleione','Alcyone','Maia','Electra','Taygete','Merope','Sterope','Celaeno'],
]

names = list(best.keys())
t0 = time.time()
count = 0
hits = []
for order in orders:
    for piece in names:
        for combo in itertools.product(HEXCHARS, repeat=4):
            variant = ''.join(combo)
            pieces = dict(best)
            pieces[piece] = variant
            keyhex = ''.join(pieces[n] for n in order)
            count += 1
            pt = try_key(keyhex)
            if pt is not None and is_readable(pt):
                hits.append((order, piece, variant, pt))
                print('HIT', order, piece, variant, pt, flush=True)
        print(f'  done {piece} for order {order[:2]}..., elapsed {time.time()-t0:.1f}s', flush=True)

print('TOTAL', count, 'elapsed', time.time()-t0, 'hits', len(hits))