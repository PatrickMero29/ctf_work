import re
import sympy as sp

text = open('/C:/ctf_work/Bushbash/out.cpp').read()
pattern = re.compile(r'using Constraint_\d+ = (\w+)<([^;]*)>;')
matches = pattern.findall(text)

def parse_args(s):
    args = []
    depth = 0
    cur = ''
    for ch in s:
        if ch == '<':
            depth += 1; cur += ch
        elif ch == '>':
            depth -= 1; cur += ch
        elif ch == ',' and depth == 0:
            args.append(cur.strip()); cur=''
        else:
            cur += ch
    if cur.strip(): args.append(cur.strip())
    return args

fv_re = re.compile(r'FlagValue<(\d+)>::Value')
N = 214
equ_rows = []
for typ, argstr in matches:
    args = parse_args(argstr)
    if typ == 'Equ':
        c1,c2,t1 = int(args[0]), int(args[1]), int(args[2])
        v1 = int(fv_re.fullmatch(args[3]).group(1))
        v2 = int(fv_re.fullmatch(args[4]).group(1))
        v3 = int(fv_re.fullmatch(args[5]).group(1))
        v4 = int(fv_re.fullmatch(args[6]).group(1))
        v5 = int(fv_re.fullmatch(args[7]).group(1))
        row = [0]*N
        row[v1]+=c1; row[v2]+=c2; row[v3]+=t1; row[v4]-=1; row[v5]-=1
        equ_rows.append(row)

A = sp.Matrix(equ_rows)
ns = A.nullspace()[0]
v = ns*125
v = [int(x) for x in v]
print(v)
chars = ''.join(chr(x) for x in v)
print(chars)