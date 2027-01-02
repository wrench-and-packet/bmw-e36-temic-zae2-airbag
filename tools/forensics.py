#!/usr/bin/env python3
"""Tells what a ZAE2 airbag module went through, from the facts that scan.py reads out of its
EEPROM dump: its life, each stored crash, the faults before and after, and signs of editing.

Pure text work on the dict from scan.analyse(). It reads no file and never prints the chassis
number. Use it through scan.py:  python3 tools/scan.py eeprom.bin -forensics

What is sure and what is an estimate is said in the text. The byte meanings were checked by
running the module's own program through made-up crashes (firetask.py). No record of a real
crash has been read yet."""

IGNITER_OPEN = {"15": "driver airbag", "17": "driver tensioner",
                "19": "passenger tensioner", "1B": "passenger airbag"}
from scan import span as _span   # days, hours, minutes, seconds, scaled to the number

SAVE_STEP = 2 ** 21          # s: the operating counter is saved at power-off and every 2^21 s
FAULT_SPAN = 2 ** 24         # s: a fault time holds the low 3 bytes of the counter
_h = _span


def _speed(ms):
    """Words for the time from wake-up to the airbag level. Classes are an estimate from
    simulated pulses on the e36_7 crash setting: they are not BMW values."""
    if ms <= 3: return "very fast build-up, a hard hit"
    if ms <= 10: return "fast build-up"
    if ms <= 30: return "moderate build-up"
    return "slow build-up, a soft or long crash"


def crash_story(c, now):
    """lines for one crash record"""
    out = []
    t = c["operating_seconds"]
    when = "Crash %d, at %s of operation" % (c["number"], _h(t))
    if now is None:
        out.append(when + ". The operating counter cannot be read, so the time after it is not known.")
    elif now + 2 >= t:
        out.append(when + ". The module had supply for %s after it (counter now %s)." % (_span(now - t), _h(now)))
        out.append("  The time from ignition-on to the crash cannot be told: the save at the last "
                   "power-off replaced the value from the start of that trip.")
        if now - t < 60:
            out.append("  The counter stopped within a minute of the crash: the module lost power "
                       "there or soon after, and was not used again.")
    else:
        out.append(when + ". The saved counter (%s) is older than the crash." % _h(now))
        out.append("  The counter is saved when the supply drops (a power-off) and every %s. So "
                   "no save came after the crash: the supply was lost too fast for it." % _span(SAVE_STEP))
        if now % SAVE_STEP:
            out.append("  The saved counter is then the end of the trip before. The crash came %s "
                       "after the ignition was switched on (to 2 s; likely)." % _span(t - now))
    plan = c["fires"]
    if not c["complete_mark"]:
        out.append("  The record was opened but never finished (no AA mark in byte 14).")
        out.append("  Bytes 0-3 are written when the first level is reached, the rest about 50 ms "
                   "after the last firing. Power was lost in between: a sign of a heavy hit or a "
                   "cut battery lead. Times and firing details were not stored.")
        if plan:
            out.append("  Planned for this crash: %s." % ", ".join(
                "%s at level %d" % (x["circuit"], x["level"]) for x in plan))
        return out

    m1, m2, m3 = c["ms_to_level_1"], c["ms_to_level_2"], c["ms_to_level_3"]
    d_ms, p_ms = c["ms_current_driver_airbag"], c["ms_current_passenger_airbag"]
    flags = int(c["flags_byte"], 16)
    bags_at = max([x["level"] for x in plan if "airbag" in x["circuit"]], default=0)
    r3 = m3 > 0 or (bags_at == 3 and (d_ms or p_ms or flags & 0x0F))
    r2 = m2 > 0 or r3 or (bags_at == 2 and (d_ms or p_ms or flags & 0x0F))
    r1 = m1 > 0 or r2
    reached = {1: r1, 2: r2, 3: r3}
    never = c.get("input_1006_6_never", c["ms_to_input_1006_6"] == 0xFF)

    if c["rear_impact"] and not r1:
        out.append("  Kind: rear impact (AA in byte 7). This program fires nothing on a rear "
                   "impact. It only stores the record and sends the crash signal.")
    elif not r1:
        out.append("  Kind: the firmware woke up and opened a record, but no level time is stored.")
    else:
        top = 3 if r3 else 2 if r2 else 1
        out.append("  Kind: frontal type. Highest level reached: %d%s." %
                   (top, " (rear-impact mark also set)" if c["rear_impact"] else ""))
        bits = []
        for n, ms in ((1, m1), (2, m2), (3, m3)):
            if reached[n]:
                bits.append("level %d after %s" % (n, "%d ms" % ms if ms else "0 ms (the same ms, or over 255)"))
        out.append("  Timing from the wake-up of the firmware (integral 125): %s." % ", ".join(bits))
        out.append("  Stored times can be 1 ms late and wrap at 256 ms.")
        bag_ms = {2: m2, 3: m3}.get(bags_at)
        if bags_at and reached[bags_at]:
            out.append("  Severity (estimate): %s." % _speed(bag_ms))
        elif bags_at:
            out.append("  Severity (estimate): below the airbag level of this coding. "
                       "A tensioner-only crash.")

    # the safing input and what each circuit got
    ms6 = c["ms_to_input_1006_6"]
    if never:
        out.append("  Input 1006.6 (likely the mechanical safing sensor) never became active. "
                   "Its contact is in the firing path, so no igniter can have had current.")
    else:
        out.append("  Input 1006.6 (likely the mechanical safing sensor) was active %s." %
                   ("when the fire task started" if ms6 == 0 else "%d ms after the fire task started" % ms6))
    for x in plan:
        if not reached[x["level"]]:
            continue
        name = x["circuit"]
        if "tensioner" in name:
            out.append("  %s: commanded at level 1%s." % (name.capitalize(),
                       ". No current without input 1006.6" if never else
                       ". The pulse is 6 ms and is not measured"))
        else:
            ms = d_ms if name.startswith("driver") else p_ms
            if ms >= 6: txt = "full pulse (6 ms with input 1006.6 active). Fired"
            elif ms >= 2: txt = "short pulse, %d ms. Likely fired" % ms
            elif ms: txt = "only %d ms of pulse. May not have fired" % ms
            else: txt = "commanded, but 0 ms with input 1006.6 active. Not fired by this module"
            out.append("  %s: %s." % (name.capitalize(), txt))
    out.append("  Passenger seat: %s." % ("occupied" if flags & 0x20 else
               "not seen as occupied (or no seat mat coded)"))
    if flags & 0x10:
        out.append("  Supply: a long dropout was seen during the crash (likely). "
                   "The battery or its lead was hit.")
    if flags & 0x0C:
        out.append("  Input 1006.6 was still open when an airbag was started: the electronic "
                   "sensor was ahead of the mechanical one.")
    if flags & 0x80:
        out.append("  The output chip gave a read-back error during the crash.")
    if flags & 0x0F:
        out.append("  Error bits are set in this record, so the module stores fault C2.")
    if not c["end_mark"]:
        out.append("  The second end mark (byte 15) is missing. It is written about 30 ms after "
                   "the record: power was lost in that gap, or the crash went on.")
    return out


def fault_story(faults, records, now):
    out = []
    if not faults:
        out.append("No fault is stored.")
        fired = [c for c in records if c["complete_mark"] and
                 (c["ms_current_driver_airbag"] or c["ms_current_passenger_airbag"])]
        if fired:
            out.append("  Airbags were fired, and a fired igniter reads as an open circuit at the "
                       "next start (likely). So the module never ran again after the crash, or "
                       "the fault memory was cleared later.")
        return out
    stamps = [(c["number"], c["operating_seconds"]) for c in records]
    for x in sorted(faults, key=lambda x: x["first_seen_seconds"]):
        t = x["first_seen_seconds"]
        rel = ""
        for n, ts in stamps:
            d = t - ts
            if d < -2:
                gone = x["gone_seconds"]
                state = ("gone before it" if gone is not None and gone < ts else "still there at the crash")
                rel = "%s before crash %d, %s" % (_span(d), n, state)
                break
            rel = ("at crash %d" % n) if d <= 5 else "%s after crash %d" % (_span(d), n)
        line = "  %s  [%s] %s, x%d, %s" % (_h(t), x["code"], x["text"], x["count"],
                                           "present" if x["present"] else "gone at " + _h(x["gone_seconds"]))
        out.append(line + (" - " + rel if rel else ""))
        if x["code"] in IGNITER_OPEN and stamps and t >= stamps[0][1] - 2:
            out.append("             fits a fired or unplugged %s igniter" % IGNITER_OPEN[x["code"]])
    for c in records:
        if not c["complete_mark"]: continue
        for code, name in (("15", "driver airbag"), ("1B", "passenger airbag")):
            ms = c["ms_current_driver_airbag"] if code == "15" else c["ms_current_passenger_airbag"]
            later = [x for x in faults if x["code"] == code and x["first_seen_seconds"] >= c["operating_seconds"] - 2]
            if ms >= 2 and not later and now is not None and now - c["operating_seconds"] > 60:
                out.append("  Crash %d fired the %s and the module ran on, but no open-circuit fault "
                           "[%s] follows. The fault memory was cleared after the crash (likely, as "
                           "part of a repair)." % (c["number"], name, code))
    out.insert(0, "Faults in order of first appearance (time = time of operation):")
    out.append("  A fault time holds 3 bytes of the counter, so it is sure only within %s of now." % _span(FAULT_SPAN))
    return out


def checks(f):
    """signs of editing, and things a buyer wants to know"""
    out = []
    recs, faults = f["crash_records"], f["faults"]
    now = f["operating_time"]["seconds"] if f["operating_time"] else None
    if not f["lock"]["set"]:
        out.append("The lock is NOT set. Diagnosis can rewrite the crash records and the "
                   "settings of such a module, so its content proves little.")
    times = [c["operating_seconds"] for c in recs]
    if times != sorted(times):
        out.append("The crash records are not in time order. The firmware fills them in order: "
                   "this memory was edited or restored from another module.")
    if [c["number"] for c in recs] != list(range(1, len(recs) + 1)):
        out.append("A record place is empty before a used one. The firmware never does that: edited.")
    if now is not None and any(t > now + SAVE_STEP + 3600 for t in times):
        out.append("A crash time is more than %s after the saved counter. The firmware saves "
                   "the counter at least that often: the counter or the record was edited." % _span(SAVE_STEP))
    codes = {x["code"] for x in faults}
    if "C2" in codes and len(recs) < 3 and not any(
            c["complete_mark"] and int(c["flags_byte"], 16) & 0x0F for c in recs):
        out.append("Fault C2 (crash memory full, or a record with error bits) is stored, but the "
                   "records do not explain it. Records were likely erased.")
    if len(recs) == 3:
        out.append("All 3 record places are used. The module still fires, but it stores fault C2 "
                   "and no further crash. It is at the end of its life as a spare.")
    if f["identity"]["software"] != "38":
        out.append("Software %s, not 38. The addresses used here are proven for 38 only: read "
                   "every line above with care." % f["identity"]["software"])
    if f["stop_reasons"]["happened"]:
        out.append("Stop reasons without a date: %s." % "; ".join(
            x["text"] for x in f["stop_reasons"]["happened"]))
    return out


def tell(f):
    """the whole story as a list of text lines"""
    i, e = f["identity"], f["equipment"]
    now = f["operating_time"]["seconds"] if f["operating_time"] else None
    recs = f["crash_records"]
    out = ["THE MODULE",
           "BMW %s, software %s, built week %s / year %s, coded on %s." %
           (i["bmw_part_number"], i["software"], i["build_week"], i["build_year"], i["coding_date"]),
           "Coded for: %s. Airbag level: %s. Seat mat: %s." %
           (", ".join(x.lower() for x in e["circuits_fitted"]) or "no circuit",
            "US (level 2)" if e["airbag_level"] == "us" else "ECE (level 3)",
            "yes" if e["seat_mat_coded"] else "no"),
           "", "ITS LIFE"]
    if now is None:
        out.append("The operating counter cannot be read.")
    else:
        out.append("%s with the ignition on. The counter is saved at power-off and "
                   "every %s." % (_h(now), _span(SAVE_STEP)))
    out += ["", "CRASHES"]
    if not recs:
        out.append("No crash record is stored. The module saw no crash that reached a level, "
                   "or its records were erased (see CHECKS).")
    else:
        out.append("%d of 3 record places are used." % len(recs))
    for n, c in enumerate(recs):
        out.append("")
        out += crash_story(c, now)
        if n:
            gap = c["operating_seconds"] - recs[n - 1]["operating_seconds"]
            out.append("  It came %s of operation after crash %d%s." % (
                _span(gap), recs[n - 1]["number"],
                ": likely the same accident, a second hit" if 0 <= gap <= 60 else ""))
    out += ["", "FAULTS"] + fault_story(f["faults"], recs, now)
    ch = checks(f)
    out += ["", "CHECKS"] + (ch if ch else ["Nothing odd found."])
    out += ["", "No acceleration curve and no speed is stored. For a fitted estimate of the "
                "crash pulse run scan.py with -rebuild."]
    return out


if __name__ == "__main__":
    # a library: run alone, it only shows what it is
    import argparse
    p = argparse.ArgumentParser(add_help=False, description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-help", "-h", action="help", help="show this help and exit")
    p.parse_args()
    p.print_help()
