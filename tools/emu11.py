#!/usr/bin/env python3
"""Small 68HC11 emulator. Runs the real airbag code from the saved memory files, offline.
CPU only: no timers, no interrupts, no serial port. Registers 1000-107F are plain memory
with optional read hooks. An unknown opcode raises an error.

It RUNS the program from your own dump. Nothing here writes a module or talks to one.
Dump folder: <repo>/dump, or the folder named in the environment variable ZAE2_DUMP."""
import argparse
import os
import sys
D = os.path.join(os.environ.get('ZAE2_DUMP') or os.path.join(
    os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'dump'), '')


SIZES = {'eeprom.bin': 640, 'program.bin': 24576, 'ram.bin': 768}   # 0D80-0FFF, A000-FFFF, 0000-02FF


def read(n):
    """one file of the dump folder, with the right size, or a clear error"""
    try:
        with open(D + n, 'rb') as f:
            b = f.read()
    except OSError as e:
        sys.exit('error: cannot read %s: %s\nPut your own dump in dump/ or set ZAE2_DUMP.' % (D + n, e.strerror))
    if len(b) != SIZES[n]:
        sys.exit('error: %s is %d bytes, it must be exactly %d' % (D + n, len(b), SIZES[n]))
    return b


def options(doc, argv=None):
    """-help and -h for a tool that takes no other option; anything else is an error"""
    p = argparse.ArgumentParser(add_help=False, description=doc,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('-help', '-h', action='help', help='show this help and exit')
    p.parse_args(argv)


def stopped(e):
    """the emulator raised RuntimeError: one line instead of a traceback"""
    sys.exit('error: the emulator stopped (%s). Is program.bin a good dump of software 38?' % e)


def load(ram=False):
    m = bytearray(65536)
    def put(a, n):
        b = read(n); m[a:a + len(b)] = b
    put(0xD80, 'eeprom.bin'); put(0xA000, 'program.bin')
    if ram: put(0, 'ram.bin')
    return m


class CPU:
    END = 0x3F00   # fake return address: unmapped

    def __init__(s, mem):
        s.m = mem; s.a = s.b = s.x = s.y = 0; s.sp = 0x2FF; s.pc = 0
        s.N = s.Z = s.V = s.C = s.H = 0; s.I = 1; s.n = 0; s.hook = {}; s.stopped = False; s.trace = None

    d = property(lambda s: s.a << 8 | s.b)
    def setd(s, v): s.a = v >> 8 & 255; s.b = v & 255
    def r(s, a):
        a &= 0xFFFF
        h = s.hook.get(a)
        return h() if h else s.m[a]
    def w(s, a, v):
        a &= 0xFFFF
        if a >= 0xA000: raise RuntimeError('write to ROM %04X at %04X' % (a, s.pc))
        s.m[a] = v & 255
    def r2(s, a): return s.r(a) << 8 | s.r(a + 1)
    def w2(s, a, v): s.w(a, v >> 8); s.w(a + 1, v)
    def f8(s): v = s.r(s.pc); s.pc = s.pc + 1 & 0xFFFF; return v
    def f16(s): v = s.r2(s.pc); s.pc = s.pc + 2 & 0xFFFF; return v
    def push(s, v): s.w(s.sp, v); s.sp = s.sp - 1 & 0xFFFF
    def pull(s): s.sp = s.sp + 1 & 0xFFFF; return s.r(s.sp)
    def push2(s, v): s.push(v & 255); s.push(v >> 8)
    def pull2(s): h = s.pull(); return h << 8 | s.pull()

    def nz8(s, v): v &= 255; s.N = v >> 7; s.Z = int(v == 0); return v
    def nz16(s, v): v &= 0xFFFF; s.N = v >> 15; s.Z = int(v == 0); return v
    def add8(s, x, y, c=0):
        t = x + y + c; s.H = ((x & 15) + (y & 15) + c) >> 4; s.C = t >> 8
        s.V = (~(x ^ y) & (x ^ t)) >> 7 & 1; return s.nz8(t)
    def sub8(s, x, y, c=0):
        t = x - y - c; s.C = int(t < 0); s.V = ((x ^ y) & (x ^ t)) >> 7 & 1; return s.nz8(t)
    def add16(s, x, y):
        t = x + y; s.C = t >> 16; s.V = (~(x ^ y) & (x ^ t)) >> 15 & 1; return s.nz16(t)
    def sub16(s, x, y):
        t = x - y; s.C = int(t < 0); s.V = ((x ^ y) & (x ^ t)) >> 15 & 1; return s.nz16(t)
    def log(s, v): s.V = 0; return s.nz8(v)

    def rmw(s, op, v):
        if op == 0: s.C = int(v != 0); q = s.nz8(-v); s.V = int(q == 0x80); return q   # NEG
        if op == 3: s.C = 1; s.V = 0; return s.nz8(~v)                                  # COM
        if op == 4: s.C = v & 1; q = s.nz8(v >> 1)                                      # LSR
        elif op == 6: c = v & 1; q = s.nz8(v >> 1 | s.C << 7); s.C = c                  # ROR
        elif op == 7: s.C = v & 1; q = s.nz8(v >> 1 | v & 0x80)                         # ASR
        elif op == 8: s.C = v >> 7; q = s.nz8(v << 1)                                   # ASL
        elif op == 9: c = v >> 7; q = s.nz8(v << 1 | s.C); s.C = c                      # ROL
        elif op == 10: s.V = int(v == 0x80); return s.nz8(v - 1)                        # DEC
        elif op == 12: s.V = int(v == 0x7F); return s.nz8(v + 1)                        # INC
        elif op == 13: s.V = s.C = 0; return s.nz8(v)                                   # TST
        elif op == 15: s.V = s.C = 0; return s.nz8(0)                                   # CLR
        else: raise RuntimeError('rmw %X at %04X' % (op, s.pc))
        s.V = s.N ^ s.C; return q

    def cond(s, k):
        return [1, 0, not (s.C | s.Z), s.C | s.Z, not s.C, s.C, not s.Z, s.Z, not s.V, s.V, not s.N, s.N,
                s.N == s.V, s.N != s.V, not (s.Z | (s.N ^ s.V)), s.Z | (s.N ^ s.V)][k]

    def call(s, a, limit=2000000):
        """Run a subroutine to its RTS. Returns the number of instructions."""
        s.push2(s.END); s.pc = a; n0 = s.n
        while s.pc != s.END:
            s.step()
            if s.stopped or s.n - n0 > limit: raise RuntimeError('stopped/limit at %04X' % s.pc)
        return s.n - n0

    def step(s):
        s.n += 1; at = s.pc
        if s.trace: s.trace(at)
        op = s.f8(); page = 0
        if op in (0x18, 0x1A, 0xCD): page = op; op = s.f8()
        ybase = page in (0x18, 0xCD)
        ix = lambda: (s.y if ybase else s.x) + s.f8()
        hi = op >> 4
        if op == 0x01: return
        if op == 0x02 or op == 0x03:
            num, den = s.d, s.x
            if op == 0x02:
                s.V = 0
                if den == 0: s.x = 0xFFFF; s.C = 1; s.Z = 0
                else: s.x = num // den; s.setd(num % den); s.C = 0; s.Z = int(s.x == 0)
            else:
                s.V = int(den <= num); s.C = int(den == 0)
                if den <= num: s.x = 0xFFFF
                else: s.x = (num << 16) // den; s.setd((num << 16) % den)
                s.Z = int(s.x == 0)
            return
        if op == 0x04: v = s.d; s.C = v & 1; s.setd(s.nz16(v >> 1)); s.V = s.C; return
        if op == 0x05: v = s.d; s.C = v >> 15; s.setd(s.nz16(v << 1)); s.V = s.N ^ s.C; return
        if op in (0x06, 0x07):
            if op == 0x07: s.a = 0xC0 | s.H << 5 | s.I << 4 | s.N << 3 | s.Z << 2 | s.V << 1 | s.C
            else: q = s.a; s.H = q >> 5 & 1; s.I = q >> 4 & 1; s.N = q >> 3 & 1; s.Z = q >> 2 & 1; s.V = q >> 1 & 1; s.C = q & 1
            return
        if op in (0x08, 0x09):
            k = 1 if op == 8 else -1
            if ybase: s.y = s.y + k & 0xFFFF; s.Z = int(s.y == 0)
            else: s.x = s.x + k & 0xFFFF; s.Z = int(s.x == 0)
            return
        if op == 0x0A: s.V = 0; return
        if op == 0x0B: s.V = 1; return
        if op == 0x0C: s.C = 0; return
        if op == 0x0D: s.C = 1; return
        if op == 0x0E: s.I = 0; return
        if op == 0x0F: s.I = 1; return
        if op == 0x10: s.a = s.sub8(s.a, s.b); return
        if op == 0x11: s.sub8(s.a, s.b); return
        if op == 0x16: s.b = s.log(s.a); return
        if op == 0x17: s.a = s.log(s.b); return
        if op == 0x1B: s.a = s.add8(s.a, s.b); return
        if op in (0x12, 0x13, 0x14, 0x15, 0x1C, 0x1D, 0x1E, 0x1F):
            a = ix() if op >= 0x1C else s.f8(); k = s.f8()
            k0 = {0x12: 2, 0x13: 3, 0x14: 0, 0x15: 1, 0x1C: 0, 0x1D: 1, 0x1E: 2, 0x1F: 3}[op]
            v = s.r(a)
            if k0 == 0: s.w(a, s.log(v | k))
            elif k0 == 1: s.w(a, s.log(v & ~k))
            else:
                rel = s.f8(); rel -= 256 * (rel > 127)
                if (~v & k == 0) if k0 == 2 else (v & k == 0): s.pc = s.pc + rel & 0xFFFF
            return
        if hi == 2:
            rel = s.f8(); rel -= 256 * (rel > 127)
            if s.cond(op & 15): s.pc = s.pc + rel & 0xFFFF
            return
        if hi == 3:
            k = op & 15
            if k == 0: v = s.sp + 1 & 0xFFFF; (setattr(s, 'y', v) if ybase else setattr(s, 'x', v))
            elif k == 1: s.sp = s.sp + 1 & 0xFFFF
            elif k == 2: s.a = s.pull()
            elif k == 3: s.b = s.pull()
            elif k == 4: s.sp = s.sp - 1 & 0xFFFF
            elif k == 5: s.sp = (s.y if ybase else s.x) - 1 & 0xFFFF
            elif k == 6: s.push(s.a)
            elif k == 7: s.push(s.b)
            elif k == 8: v = s.pull2(); (setattr(s, 'y', v) if ybase else setattr(s, 'x', v))
            elif k == 9: s.pc = s.pull2()
            elif k == 10:
                if ybase: s.y = s.y + s.b & 0xFFFF
                else: s.x = s.x + s.b & 0xFFFF
            elif k == 12: s.push2(s.y if ybase else s.x)
            elif k == 13: v = s.a * s.b; s.C = v >> 7 & 1; s.setd(v)
            else: raise RuntimeError('op %02X at %04X' % (op, at))
            return
        if hi == 4: s.a = s.rmw(op & 15, s.a); return
        if hi == 5: s.b = s.rmw(op & 15, s.b); return
        if hi in (6, 7):
            a = ix() if hi == 6 else s.f16(); k = op & 15
            if k == 14: s.pc = a & 0xFFFF; return
            v = s.r(a); q = s.rmw(k, v)
            if k != 13: s.w(a, q)
            return
        if op == 0x8D: rel = s.f8(); rel -= 256 * (rel > 127); s.push2(s.pc); s.pc = s.pc + rel & 0xFFFF; return
        if op == 0x8F:
            if ybase: v = s.y; s.y = s.d
            else: v = s.x; s.x = s.d
            s.setd(v); return
        if op == 0xCF: s.stopped = True; return
        # 80-FF: register with immediate / direct / indexed / extended
        k = op & 15; mode = hi & 3; isb = hi >= 12
        wide = k in (3, 12, 14) or (k == 13 and isb) or (k == 15)
        store = k in (7, 15) or (k == 13 and isb)
        if mode == 0: ea = s.pc; s.pc = s.pc + (2 if wide else 1) & 0xFFFF
        elif mode == 1: ea = s.f8()
        elif mode == 2:
            # CD page: index is Y for X operations; 1A page: index is X for Y operations and CPD
            ea = ix()
        else: ea = s.f16()
        if mode == 0 and store: raise RuntimeError('op %02X at %04X' % (op, at))
        if k == 13 and not isb: s.push2(s.pc); s.pc = ea & 0xFFFF; return   # JSR
        R = 'b' if isb else 'a'
        if not wide:
            A = s.b if isb else s.a
            if k == 7: s.w(ea, s.log(A)); return
            v = s.r(ea)
            if k == 0: q = s.sub8(A, v)
            elif k == 1: s.sub8(A, v); return
            elif k == 2: q = s.sub8(A, v, s.C)
            elif k == 4: q = s.log(A & v)
            elif k == 5: s.log(A & v); return
            elif k == 6: q = s.log(v)
            elif k == 8: q = s.log(A ^ v)
            elif k == 9: q = s.add8(A, v, s.C)
            elif k == 10: q = s.log(A | v)
            elif k == 11: q = s.add8(A, v)
            else: raise RuntimeError('op %02X at %04X' % (op, at))
            setattr(s, R, q); return
        if k == 3:
            v = s.r2(ea)
            if isb: s.setd(s.add16(s.d, v))
            elif page in (0x1A, 0xCD): s.sub16(s.d, v)        # CPD
            else: s.setd(s.sub16(s.d, v))
            return
        useY = page == 0x18 or page == 0x1A
        if k == 12:
            v = s.r2(ea)
            if isb: s.setd(s.nz16(v)); s.V = 0                # LDD
            else: s.sub16(s.y if useY else s.x, v)            # CPX / CPY
            return
        if k == 13: s.w2(ea, s.nz16(s.d)); s.V = 0; return    # STD
        if k == 14:
            v = s.nz16(s.r2(ea)); s.V = 0
            if not isb: s.sp = v
            elif useY: s.y = v
            else: s.x = v
            return
        if k == 15:
            v = s.sp if not isb else (s.y if useY else s.x)
            s.w2(ea, s.nz16(v)); s.V = 0; return


def main():
    m = load(); ref = read('ram.bin'); c = CPU(m)
    n = c.call(0xBE38); print('ROM check BE38: result B =', c.b, '(0 = good)', n, 'instructions')
    c = CPU(load()); c.m[0x12F] = 0xFF
    c.hook[0xE4] = lambda: 0x40  # no timer here: fake the tick that D612 waits for
    c.call(0xD600); print('D600 load settings: B =', c.b)
    same = [i for i in range(0xD3, 0xDA) if c.m[i] == ref[i]] + [i for i in range(0x153, 0x172) if c.m[i] == ref[i]]
    print('flags, job mask, calibration equal to the saved RAM: %d of %d' % (len(same), 7 + 31))
    for s_, d_ in ((0x165, 0xAC), (0x166, 0xAD), (0x163, 0xAE), (0x164, 0xAF)): c.m[d_] = c.m[s_]
    c.call(0xAD2C); print('AD2C unpack: B =', c.b, '; checksum cell', c.m[0xAA:0xAC].hex())
    diff = [(hex(i), c.m[i], ref[i]) for i in range(2, 0x64) if c.m[i] != ref[i]]
    print('RAM 0002-0063 different from the saved RAM:', diff)
    print('derived 01F0-01FC', c.m[0x1F0:0x1FD].hex(), ref[0x1F0:0x1FD].hex())


if __name__ == '__main__':
    options(__doc__)
    try:
        main()
    except RuntimeError as e:
        stopped(e)
