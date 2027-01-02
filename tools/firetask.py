#!/usr/bin/env python3
"""Runs a whole crash on the saved airbag program: the 1 ms crash calculation (AEBA) together
with the fire task (E79F), until the program has written its crash record (the 16-byte entry
at 0DB2, 0DC2 or 0DD2) into the emulated EEPROM.

Use: a record made by the real program, for a made-up acceleration curve. It shows what a
stored record means, and it gives test data without a crashed module.

Not modelled: the output chip (calls AB62 and AB6A return at once), the supply, the igniters.
The EEPROM writer EFBB is done in one step. The safing input 1006.6 is a function that you give.
The fire task gets `per_ms` instructions between two 1 ms interrupts. The real value is not
measured: at a 4 MHz bus the interrupt leaves roughly 250 to 500. In that range a stored time
changes by 1 ms at most.

It RUNS the program from your own dump (eeprom.bin, program.bin). Nothing is sent to a module.
Dump folder: <repo>/dump, or the folder named in the environment variable ZAE2_DUMP."""
from crashsim import boot, pulse, W, S
from emu11 import options, stopped

STUBS = (0xAB62, 0xAB6A)      # output chip transfers
SLOTS = (0x0DB2, 0x0DC2, 0x0DD2)


def crash(a1, a2, n=400, safing=lambda t, integral: integral >= 60, occupied=True,
          seconds=3600000, per_ms=350, settle=100, **k):
    """a1, a2: functions ms -> counts above zero, one per accelerometer.
    safing: function (ms, integral) -> True while input 1006.6 is active.
    seconds: operating counter at the crash. k: as crashsim.boot (image, flags, rom).
    Returns (640 EEPROM bytes after the crash, facts)."""
    c = boot(**k); m = c.m
    m[0xCF] = 1 if occupied else 0
    m[0x146:0x14A] = seconds.to_bytes(4, 'big')
    slot = sum(1 for a in SLOTS if bytes(m[a:a + 16]) != b'\xff' * 16)
    m[0x172] = slot                                           # next free record, as the start-up search does
    m[0x26D] = 0x02; m[0x26E] = 0x40 + 15 * slot              # pointer to its RAM copy (EDFC)
    for i in range(0x240, 0x26D): m[i] = 0
    st = {'t': -settle, 'safe': False}
    c.hook[0x1006] = lambda: (m[0x1006] & ~0x40) | (0x40 if st['safe'] else 0)
    clip = lambda v: max(0, min(255, int(round(v))))
    first = {}

    def tick():
        """the work of the 1 ms interrupt: clock 0120, two samples per channel, AEBA"""
        t = st['t']
        x1, x2 = (a1(t), a2(t)) if t >= 0 else (0, 0)
        y1, y2 = (a1(t + .5), a2(t + .5)) if t >= 0 else (0, 0)
        g1, g2 = 128 / m[0xAE], 128 / m[0xAF]
        m[0x6B] = clip(128 + x1 * g1); m[0x6D] = clip(128 + x2 * g2)
        m[0x1031] = clip(128 + y1 * g1); m[0x1032] = clip(128 + y2 * g2)
        v = (W(c, 0x120) + 1) & 0xFFFF; m[0x120] = v >> 8; m[0x121] = v & 255
        saved = (c.a, c.b, c.x, c.y, c.sp, c.pc, c.N, c.Z, c.V, c.C, c.H, c.I)
        c.sp = 0x2A0                                          # the interrupt's own stack
        c.call(0xAEBA)
        (c.a, c.b, c.x, c.y, c.sp, c.pc, c.N, c.Z, c.V, c.C, c.H, c.I) = saved
        st['safe'] = bool(safing(t, S(c, 0x98)))
        for bit, name in ((7, 'ready'), (2, 'L1'), (0, 'L2'), (1, 'L3'), (3, 'rear')):
            if m[0xA7] >> bit & 1 and name not in first: first[name] = t
        st['t'] = t + 1

    while st['t'] < n and not m[0xA7]:                        # quiet until a crash flag (A4D9)
        tick()
    facts = dict(first=first, done=False, writes=[], slot=slot)
    if m[0xA7]:
        m[0xB0] |= 8                                          # crash mode (A59B)
        c.sp = 0x2FF; c.push2(c.END); c.pc = 0xE79F; k = 0
        while st['t'] < n + 600:
            pc = c.pc
            if pc == 0xE883:                                  # the idle loop at the end of the task
                facts['done'] = True; break
            if pc in STUBS:
                c.pc = c.pull2(); continue
            if pc == 0xEFBB:                                  # EEPROM block writer
                src, sp = c.d, c.sp
                dest = m[sp + 3] << 8 | m[sp + 4]; cnt = m[sp + 5]; cell = m[sp + 6] << 8 | m[sp + 7]
                m[dest:dest + cnt] = m[src:src + cnt]; m[cell] |= 0x20
                facts['writes'].append((st['t'], dest, bytes(m[src:src + cnt])))
                c.b = 1; c.pc = c.pull2(); continue
            c.step(); k += 1
            if k >= per_ms:
                k = 0; tick()
                if not m[0xA7]: m[0xB0] &= ~8
    facts['record'] = bytes(m[SLOTS[slot]:SLOTS[slot] + 16]) if slot < 3 else None
    return bytes(m[0xD80:0x1000]), facts


def main():
    print('pulse on both sensors: peak counts, ms -> first ms of each flag, the record, the writes')
    for peak, ms in ((70, 80), (50, 80), (30, 80), (25, 100), (20, 120), (-60, 80)):
        ee, f = crash(pulse(peak, ms), pulse(peak, ms))
        print('%4d %4d  %s' % (peak, ms, f['first']))
        print('           record: %s' % f['record'].hex(' '))
        for t, dest, bs in f['writes']:
            print('           at %3d ms: %2d bytes to %04X' % (t, len(bs), dest))
    print('\nsafing input never active, peak 50, 80 ms')
    ee, f = crash(pulse(50, 80), pulse(50, 80), safing=lambda t, i: False)
    print('           record: %s' % f['record'].hex(' '))
    print('\nsafing input active 13 ms after the wake-up')
    ee, f = crash(pulse(50, 80), pulse(50, 80), safing=lambda t, i: t >= 32)
    print('           record: %s  %s' % (f['record'].hex(' '), f['first']))


if __name__ == '__main__':
    options(__doc__)
    try:
        main()
    except RuntimeError as e:
        stopped(e)
