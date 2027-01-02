#!/usr/bin/env python3
"""Fits made-up crash pulses to the times of one stored crash record.

A record holds no acceleration curve. It holds the ms from the wake-up of the firmware to
level 1, 2 and 3. This tool runs the module's own crash calculation (AEBA), with the crash
settings and calibration of the dump under test, on a family of pulses, and keeps the pulses
that give the same times. The result is a range, not a measurement.

Pulse family: half sine-squared, the same on both accelerometers (a straight frontal hit),
lengths 40 to 150 ms. A real crash pulse has another shape, so the true values can lie
outside the range.

Scale: the accelerometer type is not known. One count is 0.36 g (55 mV/g part) or 0.51 g
(38 mV/g part) along the sensor axis. If the two sensors sit at 45 degrees to the driving
direction, divide by 0.707: 0.51 or 0.72 g. Simulated barrier pulses of 100 ms reach the
airbag level at 12, 16, 17 or 24 km/h for these four cases. Published fire limits are near
20 to 30 km/h, so the band 0.51 to 0.72 g per count is the likely one. That is an estimate.

It RUNS the program from your own dump (program.bin; eeprom.bin must be there too).
Use it through scan.py:  python3 tools/scan.py other-eeprom.bin -rebuild"""
import math
import sys

G_LIKELY = (0.51, 0.72)       # g per count along the car, likely band
G_POSSIBLE = (0.36, 0.72)     # possible band
KMH = 9.81e-3 * 3.6           # km/h per (g * ms)
LENGTHS = (40, 60, 80, 100, 120, 150)


def _runner(image):
    """Returns sim(peak, ms) -> first ms of each flag. Boots once and restores the memory per run."""
    from crashsim import boot           # needs the dump folder: imported late
    c = boot(image=image); m = c.m; snap = bytes(m)
    clip = lambda v: max(0, min(255, int(round(v))))

    def sim(peak, ms, stop=("L3",)):
        m[:] = snap
        first = {}
        a = lambda t: peak * math.sin(math.pi * t / ms) ** 2 if 0 <= t < ms else 0
        g1, g2 = 128 / m[0xAE], 128 / m[0xAF]
        for t in range(-20, ms + 40):
            x, y = a(t), a(t + .5)
            m[0x6B] = clip(128 + x * g1); m[0x6D] = clip(128 + x * g2)
            m[0x1031] = clip(128 + y * g1); m[0x1032] = clip(128 + y * g2)
            c.call(0xAEBA)
            a7 = m[0xA7]
            m[0xB0] = m[0xB0] | 8 if a7 else m[0xB0] & ~8
            for bit, name in ((7, "ready"), (2, "L1"), (0, "L2"), (1, "L3")):
                if a7 >> bit & 1 and name not in first: first[name] = t
            if all(s in first for s in stop) and t > first[stop[-1]] + 2: break
        return first
    return sim


def _match(first, want):
    """want: level name -> stored ms, or None when the level was not reached"""
    if "ready" not in first: return False
    for name, ms in want.items():
        if ms is None:
            if name in first: return False
        else:
            if name not in first: return False
            if ms - (first[name] - first["ready"]) not in (0, 1): return False   # stored 0 or 1 ms late
    return True


def fit(record, image, progress=None):
    """record: one dict of scan.analyse()['crash_records']. image: the 640 EEPROM bytes.
    Returns a dict with the matching pulses, or a reason why nothing can be fitted."""
    if not record["complete_mark"]:
        return {"fitted": False, "why": "the record is not complete: no times are stored"}
    m1, m2, m3 = record["ms_to_level_1"], record["ms_to_level_2"], record["ms_to_level_3"]
    if not (m1 or m2 or m3):
        return {"fitted": False, "why": "no level time is stored (a rear impact, or a wake-up only)"}
    hi = 3 if m3 else 2 if m2 else 1
    want = {"L1": m1, "L2": m2 if hi >= 2 else None, "L3": m3 if hi >= 3 else None}
    stop = ("L%d" % hi,) if hi == 3 else ("L%d" % hi, )
    sim = _runner(image)
    rows = []
    for ms in LENGTHS:
        if progress: progress(ms)
        ok = []
        for peak in range(8, 81, 2):
            if _match(sim(peak, ms, stop if hi == 3 else ("L3",)), want): ok.append(peak)
        fine = set()
        for p in ok:                                   # refine around each coarse hit
            for q in (p - 1.5, p - 1, p - .5, p, p + .5, p + 1, p + 1.5):
                if 1 <= q <= 80 and _match(sim(q, ms, stop if hi == 3 else ("L3",)), want): fine.add(q)
        if not fine: continue
        lo, hi_p = min(fine), max(fine)
        f = sim((lo + hi_p) / 2, ms, stop if hi == 3 else ("L3",))
        t_fire = f["ready"] + {1: m1, 2: m2, 3: m3}[hi]
        def dv(peak, upto):                            # count * ms under the pulse up to a time
            return sum(peak * math.sin(math.pi * t / ms) ** 2 for t in range(0, min(upto, ms)))
        rows.append({"pulse_ms": ms, "peak_counts": [lo, hi_p], "wake_up_ms": f["ready"],
                     "top_level_ms": t_fire,
                     "dv_to_top_level": [round(dv(lo, t_fire)), round(dv(hi_p, t_fire))],
                     "dv_whole_pulse": [round(lo * ms / 2), round(hi_p * ms / 2)]})
    if not rows:
        return {"fitted": False, "why": "no pulse of the family gives these times. The crash had "
                "another shape (an offset or pole hit, two hits), or a time wrapped at 256 ms"}
    return {"fitted": True, "top_level": hi, "rows": rows}


def render(number, r):
    out = ["Crash %d: fitted pulses" % number]
    if not r["fitted"]:
        return out + ["  Not fitted: %s." % r["why"]]
    out.append("  Pulses (half sine-squared, straight frontal) that make the module store the same times:")
    out.append("  length  peak counts  wake-up  level %d   speed change to level %d, likely scale" %
               (r["top_level"], r["top_level"]))
    for x in r["rows"]:
        a, b = x["dv_to_top_level"]
        out.append("  %4d ms  %4.1f - %4.1f  %4d ms  %4d ms   %4.1f - %4.1f km/h" % (
            x["pulse_ms"], x["peak_counts"][0], x["peak_counts"][1], x["wake_up_ms"],
            x["top_level_ms"], a * G_LIKELY[0] * KMH, b * G_LIKELY[1] * KMH))
    pk = [p for x in r["rows"] for p in x["peak_counts"]]
    dv = [d for x in r["rows"] for d in x["dv_to_top_level"]]
    tt = [x["top_level_ms"] for x in r["rows"]]
    whole = [d for x in r["rows"] for d in x["dv_whole_pulse"]]
    lo, hi = min(pk), max(pk)
    out += ["  Result, over all lengths that fit:",
            "    peak deceleration : %.0f - %.0f counts = %.0f - %.0f g (likely scale), %.0f - %.0f g (possible)" % (
                lo, hi, lo * G_LIKELY[0], hi * G_LIKELY[1], lo * G_POSSIBLE[0], hi * G_POSSIBLE[1]),
            "    level %d came       : %d - %d ms after the start of the pulse" % (r["top_level"], min(tt), max(tt)),
            "    speed lost by then: %.0f - %.0f km/h (likely), %.0f - %.0f km/h (possible)" % (
                min(dv) * G_LIKELY[0] * KMH, max(dv) * G_LIKELY[1] * KMH,
                min(dv) * G_POSSIBLE[0] * KMH, max(dv) * G_POSSIBLE[1] * KMH),
            "    whole pulse       : %.0f - %.0f km/h (likely), if the crash had this shape and length" % (
                min(whole) * G_LIKELY[0] * KMH, max(whole) * G_LIKELY[1] * KMH),
            "  The speed lost by the firing point is the firmer figure. The module stores nothing",
            "  after it, so the speed of the whole crash is open at the top.",
            "  A peak of 80 counts is the sensor limit: a range that ends there is open at the top."]
    return out


def progress_to_stderr(ms):
    sys.stderr.write("  fitting pulses of %d ms ...\n" % ms); sys.stderr.flush()


if __name__ == "__main__":
    # a library: run alone, it only shows what it is
    import argparse
    p = argparse.ArgumentParser(add_help=False, description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-help", "-h", action="help", help="show this help and exit")
    p.parse_args()
    p.print_help()
