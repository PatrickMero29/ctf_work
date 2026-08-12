import gdb

gdb.execute("set pagination off")
gdb.execute("break *0x28cdf0")
gdb.execute("run < /tmp/input.txt")

log = open("/tmp/trace.log", "w")

END_GUESS = 0x28cdf0 + 44647

count = 0
max_steps = 30000
try:
    while count < max_steps:
        pc = int(gdb.parse_and_eval("$pc"))
        if pc >= END_GUESS or pc < 0x28cdf0:
            log.write(f"STOPPED at pc={hex(pc)} after {count} steps\n")
            break
        try:
            insn = gdb.execute("x/1i $pc", to_string=True).strip()
        except Exception as e:
            insn = f"<error reading insn: {e}>"
        log.write(f"{hex(pc)}: {insn}\n")
        log.flush()
        try:
            gdb.execute("nexti", to_string=True)
        except Exception as e:
            log.write(f"STEP ERROR at {hex(pc)}: {e}\n")
            break
        count += 1
except Exception as e:
    log.write(f"OUTER ERROR: {e}\n")

log.write(f"total steps: {count}\n")
log.close()
gdb.execute("quit")