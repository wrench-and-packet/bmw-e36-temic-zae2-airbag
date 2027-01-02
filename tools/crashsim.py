#!/usr/bin/env python3
"""Runs the real crash calculation (AEBA) and firing choice (EEB5, ECD4) of the saved airbag
program on made-up acceleration curves. One call = 1 ms. Input = steps above zero of each sensor
(1 step = about 1 unit).

It RUNS the program from your own dump (eeprom.bin, program.bin; ram.bin too when run alone). Nothing is sent to a module.
Dump folder: <repo>/dump, or the folder named in the environment variable ZAE2_DUMP."""
import math
from emu11 import CPU, load, read, options, stopped


def boot(flags=None, rom=False, image=None):
    """image: another module's 640-byte EEPROM to use in place of dump/eeprom.bin"""
    m = load()
    if image is not None: m[0xD80:0x1000] = image
    if flags:
        for i, v in enumerate(flags): m[0xE51 + i] = m[0xE54 + i] = v
    if rom:                       # one wrong byte in copy 1: the built-in crash set is used
        m[0xE6D] ^= 1
    c = CPU(m); c.hook[0xE4] = lambda: 0x40
    m[0x12F] = 0xFF
    c.call(0xD600); c.loaded = c.b
    for s, d in ((0x165, 0xAC), (0x166, 0xAD), (0x163, 0xAE), (0x164, 0xAF)): m[d] = m[s]
    c.call(0xAD2C); c.unpack = c.b
    return c


W = lambda c, a: c.m[a] << 8 | c.m[a + 1]
S = lambda c, a: W(c, a) - 65536 * (W(c, a) > 32767)


def run(a1, a2, n, settle=100, **k):
    """a1, a2: functions ms -> units. Returns rows and the first time of each level."""
    c = boot(**k); rows = []; first = {}
    clip = lambda v: max(0, min(255, int(round(v))))
    for t in range(-settle, n):
        x1, x2 = (a1(t), a2(t)) if t >= 0 else (0, 0)
        y1, y2 = (a1(t + .5), a2(t + .5)) if t >= 0 else (0, 0)
        # Undo the calibration gain, so that both channels see the wanted acceleration.
        # The code uses the mean of two samples: one at the tick (6B, 6D) and one later in the
        # same ms, read from the converter (1031, 1032). Assumed here: 0.5 ms later.
        g1, g2 = 128 / c.m[0xAE], 128 / c.m[0xAF]
        c.m[0x6B] = clip(128 + x1 * g1); c.m[0x6D] = clip(128 + x2 * g2)
        c.m[0x1031] = clip(128 + y1 * g1); c.m[0x1032] = clip(128 + y2 * g2)
        c.call(0xAEBA)
        a7 = c.m[0xA7]
        c.m[0xB0] = c.m[0xB0] | 8 if a7 else c.m[0xB0] & ~8      # crash mode, as A59B and A567 do
        for bit, name in ((7, 'ready'), (2, 'L1'), (0, 'L2'), (1, 'L3'), (3, 'rear'), (6, 'side')):
            if a7 >> bit & 1 and name not in first: first[name] = t
        rows.append((t, x1, x2, S(c, 0x98), W(c, 0x200), W(c, 0x202), c.m[0x9F], a7))
    return rows, first, c


def pulse(peak, ms, start=0):
    """half sine-squared pulse"""
    return lambda t: peak * math.sin(math.pi * (t - start) / ms) ** 2 if start <= t < start + ms else 0


def plan(flags, occupied=True, child=0, df=0):
    """firing choice EEB5: which circuit at which level"""
    c = boot(flags=flags); c.m[0xCF] = (1 if occupied else 0) | child; c.m[0xDF] = df
    c.call(0xEEB5); e = c.m[0xE1]
    lv = lambda lo, hi: 'L2' if e & lo else 'L3' if e & hi else '-'
    return dict(driver_tens='L1' if e & 4 else '-', driver_bag=lv(1, 0x10), pass_tens='L1' if e & 8 else '-', pass_bag=lv(2, 0x20), raw=e)


def main():
    REF = read('ram.bin')                  # compared with the settings cells below
    c = boot(); m = c.m
    print('load B=%d unpack B=%d' % (c.loaded, c.unpack))
    rng = list(range(2, 0x65)) + list(range(0xD3, 0xDA)) + list(range(0x153, 0x172)) + list(range(0x1F0, 0x1F4)) + list(range(0x1F9, 0x1FC))
    bad = [(hex(i), m[i], REF[i]) for i in rng if m[i] != REF[i]]
    print('settings cells equal to the saved RAM: %d of %d' % (len(rng) - len(bad), len(rng)), bad[:12])
    print('\npulses, both sensors equal: peak units, ms -> first ms of each level')
    for p, d in ((70, 80), (50, 80), (40, 80), (30, 80), (25, 100), (20, 100), (15, 120), (10, 120), (6, 150), (3, 300), (40, 10), (70, 6), (80, 10), (-60, 80)):
        r, f, c = run(pulse(p, d), pulse(p, d), d + 60)
        print('%4d %4d  max sum %5d  thr %s  %s' % (p, d, max(x[3] for x in r), sorted({(x[4]) for x in r}), f))
    print('\nunequal: one sensor at 30%')
    for p, d in ((70, 80), (50, 80), (30, 80)):
        r, f, c = run(pulse(p, d), pulse(.3 * p, d), d + 60); print(p, d, max(x[3] for x in r), sorted({x[4] for x in r}), f)
    print('\nfiring choice')
    for nm, fl in (('this car 8F 01', (0x8F, 1, 0xF2)), ('us 8F 03', (0x8F, 3, 0xF2)), ('ece buckles BF 01', (0xBF, 1, 0xF2)), ('us buckles BF 03', (0xBF, 3, 0xF2))):
        for occ in (1, 0):
            for bn, df in (('unclear', 0), ('both belted', 1 | 4), ('both open', 0)):
                print(nm, 'occ', occ, bn, plan(fl, occ, df=df))


if __name__ == '__main__':
    options(__doc__)
    try:
        main()
    except RuntimeError as e:
        stopped(e)
