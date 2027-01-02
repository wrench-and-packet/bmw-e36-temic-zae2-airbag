#!/usr/bin/env python3
"""Read an EEPROM dump of the BMW E36/Z3 Temic ZAE2 airbag module (65.77-8374798)
and print its identity, coding, stored faults and crash records in plain words.

READ-ONLY and offline. It opens one dump file (and data/fault-codes.csv) and prints.
It never writes, and it never talks to a module.

The chassis number is never printed. Accelerometer serial numbers and the lot code
are printed only with -serials, so the default output is safe to post.

Byte meanings: docs/03-settings-memory.md. Fault codes: docs/04-diagnosis.md.
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))   # forensics.py, rebuild.py

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
DEFAULT_DUMP = os.path.join(ROOT, "dump", "eeprom.bin")
CODES_CSV = os.path.join(ROOT, "data", "fault-codes.csv")

BASE = 0x0D80   # first address held in the EEPROM image
SIZE = 0x280    # 640 bytes: 0D80-0FFF

CIRCUITS = ["Driver airbag", "Driver tensioner", "Passenger tensioner", "Passenger airbag"]

# ROM defaults used by the module when the two copies of a block differ
ROM_FLAGS = bytes((0x0F, 0x00, 0x00))
ROM_JOBS = bytes((0xC7, 0xFF, 0xF5, 0x00))

# name, copy 1, copy 2, length
BLOCKS = [("equipment flags", 0x0E51, 0x0E54, 3),
          ("job mask", 0x0E60, 0x0E64, 4),
          ("calibration", 0x0F0B, 0x0F2B, 31),
          ("crash parameters", 0x0E6A, 0x0EBA, 80)]

# fire plan byte (RAM 00E1): bit -> (circuit, level)
FIRE_PLAN = [(0x04, "driver tensioner", 1), (0x08, "passenger tensioner", 1),
             (0x01, "driver airbag", 2), (0x02, "passenger airbag", 2),
             (0x10, "driver airbag", 3), (0x20, "passenger airbag", 3)]

# byte 13 of a crash record
CRASH_FLAGS = [(0x01, "driver airbag had current for under 2 ms"),
               (0x02, "passenger airbag had current for under 2 ms"),
               (0x04, "input 1006.6 was open when the driver airbag was started"),
               (0x08, "input 1006.6 was open when the passenger airbag was started"),
               (0x10, "long supply dropout (likely)"),
               (0x20, "passenger seat occupied"),
               (0x80, "output chip read-back error")]

# byte 0FB7: bit -> meaning. A CLEARED bit means the event happened.
STOP_REASONS = ["stack guard overwritten",
                "1 ms task ran too long",
                "output chip did not answer right, three tries (first check)",
                "output chip did not answer right, three tries (second check)",
                "start sequence came back where it must not",
                "accelerometer self-test waited over 200 ms for input 1006.7",
                "clock / timer test failed",
                "stop during early start"]

LAST_JOB = 0x19
JOB_NOTES = {0x05: "no effect, the program calls it directly",
             0x06: "no effect, the program calls it directly",
             0x18: "empty routine", 0x19: "empty routine"}


def load_fault_codes(path=CODES_CSV):
    try:
        with open(path, newline="", encoding="utf-8") as f:
            return {int(row["code"], 16): row for row in csv.DictReader(f)}
    except FileNotFoundError:
        sys.exit("error: data/fault-codes.csv is missing (expected at %s). "
                 "Get the whole repository, not only tools/." % path)


def bcd(bs):
    return "".join("%02X" % b for b in bs)


def hexs(bs):
    return " ".join("%02X" % b for b in bs)


def hours(secs):
    return round(secs / 3600, 1)


def span(secs):
    """A time in seconds as days, hours, minutes and seconds, from the largest unit that is
    not zero: 12455974 -> '144 d 3 h 59 min 34 s', 95 -> '1 min 35 s'."""
    secs = int(round(abs(secs)))
    parts = [(secs // 86400, "d"), (secs // 3600 % 24, "h"), (secs // 60 % 60, "min"), (secs % 60, "s")]
    txt = " ".join("%d %s" % (v, u) for v, u in parts if v)
    return txt or "0 s"


def decode_crash_record(number, rec):
    complete = rec[14] == 0xAA
    out = {
        "number": number,
        "fire_plan": "%02X" % rec[0],
        "fires": [{"circuit": c, "level": lv} for bit, c, lv in FIRE_PLAN if rec[0] & bit],
        "fire_plan_unknown_bits": "%02X" % (rec[0] & 0xC0),
        "operating_seconds": int.from_bytes(rec[1:4], "big") * 2,
        "complete_mark": complete,
        "end_mark": rec[15] == 0x01,
    }
    out["operating_hours"] = hours(out["operating_seconds"])
    if not complete:
        return out            # bytes 4-14 are written at the end of the crash
    out.update({
        "ms_to_level_1": rec[4], "ms_to_level_2": rec[5], "ms_to_level_3": rec[6],
        "rear_impact": rec[7] == 0xAA,
        "side_bag_left": rec[8] == 0xAA, "side_bag_right": rec[9] == 0xAA,
        "ms_to_input_1006_6": rec[10], "input_1006_6_never": rec[10] == 0xFF,
        "ms_current_driver_airbag": rec[11], "ms_current_passenger_airbag": rec[12],
        "flags_byte": "%02X" % rec[13],
        "flags": [text for bit, text in CRASH_FLAGS if rec[13] & bit],
    })
    return out


def analyse(data, codes, serials=False):
    """Return every fact as a plain dict. Never includes the chassis number."""
    def g(a):
        return data[a - BASE]

    def r(a, n):
        return data[a - BASE:a - BASE + n]

    f = {}

    idb = r(0x0FDD, 12)
    cod2 = r(0x0FE9, 10)
    f["identity"] = {
        "part_number": bcd(idb[0:4]), "bmw_part_number": bcd(idb[0:4])[1:],
        "build_week": bcd(idb[8:9]), "build_year": bcd(idb[9:10]),
        "software": bcd(idb[11:12]),
        "coding_series": bcd(cod2[0:1]),
        "coding_date": "%s.%s.%s" % (bcd(cod2[1:2]), bcd(cod2[2:3]), bcd(cod2[3:4])),
    }

    lock = r(0x0DE2, 3)
    f["lock"] = {"set": lock != b"\xff\xff\xff", "stamp": hexs(lock)}
    f["diagnosis_enable"] = {"enabled": g(0x0DE5) == 0x03, "byte": "%02X" % g(0x0DE5)}

    copies = {}
    for name, a1, a2, n in BLOCKS:
        copies[name] = {"equal": r(a1, n) == r(a2, n), "bytes": n}
    f["copies"] = copies

    crash_copies = []
    words = []
    for a in (0x0E6A, 0x0EBA):
        blk = r(a, 80)
        total = sum(blk[0:78]) & 0xFFFF
        stored = (blk[78] << 8) | blk[79]
        words.append(stored)
        crash_copies.append({"address": "%04X" % a, "ok": total == stored,
                             "sum": "%04X" % total, "stored": "%04X" % stored})
    f["crash_parameters"] = {
        "copies": crash_copies,
        "never_coded": words == [0xFFFF, 0xFFFF] or words == [0, 0],
    }

    flags = r(0x0E51, 3)
    b0, b1 = flags[0], flags[1]
    f["equipment"] = {
        "flags": hexs(flags), "copy_2": hexs(r(0x0E54, 3)),
        "in_use": hexs(flags if copies["equipment flags"]["equal"] else ROM_FLAGS),
        "circuits_fitted": [CIRCUITS[i] for i in range(4) if b0 & (1 << i)],
        "airbag_level": "us" if b1 & 0x02 else "ece",
        "seat_mat_coded": bool(b1 & 0x01),
        "child_seat_coded": bool(b1 & 0x80),
        "driver_buckle_coded": bool(b0 & 0x10),
        "passenger_buckle_coded": bool(b0 & 0x20),
        "side_airbags_coded": [n for n, m in (("left", 0x04), ("right", 0x08),
                               ("rear left", 0x10), ("rear right", 0x20)) if b1 & m],
    }

    jobs = r(0x0E60, 4)
    if not copies["job mask"]["equal"]:
        jobs = ROM_JOBS
    f["job_mask"] = {
        "mask": hexs(r(0x0E60, 4)), "in_use": hexs(jobs),
        "jobs_off": [{"job": "%02X" % n, "note": JOB_NOTES.get(n, "")}
                     for n in range(LAST_JOB + 1) if not jobs[n // 8] & (1 << (n % 8))],
    }

    f["accelerometers"] = {
        "gain_1": round(g(0x0F1B) / 128, 2), "gain_2": round(g(0x0F1C) / 128, 2),
        "zero_1": "%02X" % g(0x0F1D), "zero_2": "%02X" % g(0x0F1E),
    }
    if serials:
        def text(a, n):
            raw = r(a, n)
            return raw.decode() if all(32 <= c < 127 for c in raw) else None
        f["serials"] = {"accelerometer_1": text(0x0F4B, 8),
                        "accelerometer_2": text(0x0F55, 8),
                        "lot_code": text(0x0FBF, 10)}

    # operating time: 4-byte seconds counter at 0E36 + pointer
    ptr = g(0x0E50)
    now = None
    if ptr % 2 == 0 and ptr <= 0x16:
        now = int.from_bytes(r(0x0E36 + ptr, 4), "big")
        if now == 0xFFFFFFFF:
            now = None
    f["operating_time"] = None if now is None else {"seconds": now, "hours": hours(now)}

    def full_time(low3):
        """A fault entry keeps the low 3 bytes of the seconds counter."""
        v = int.from_bytes(low3, "big")
        if now is not None:
            t = (now & 0xFF000000) | v
            # the counter is saved only now and then, so a time can be a bit later
            if t > now + 2 ** 21 and t >= 2 ** 24:
                t -= 2 ** 24
            v = t
        return v

    faults = []
    for i in range(10):
        e = r(0x0DE6 + i * 8, 8)
        if e[0] == 0xFF:
            continue
        row = codes.get(e[0])
        if row:
            text = "%s: %s" % (row["subject"], row["meaning"])
            cls, lamp = row["class"], row["lamp"]
        else:
            text = ("internal control unit fault" if e[0] >= 0x64 else "unknown fault")
            cls, lamp = "unknown", "not known"
        present = e[5:8] == b"\xff\xff\xff"
        faults.append({"place": i + 1, "code": "%02X" % e[0], "text": text,
                       "count": e[1], "present": present,
                       "first_seen_seconds": full_time(e[2:5]),
                       "first_seen_hours": hours(full_time(e[2:5])),
                       "gone_seconds": None if present else full_time(e[5:8]),
                       "gone_hours": None if present else hours(full_time(e[5:8])),
                       "class": cls, "lamp": lamp})
    f["faults"] = faults

    records = []
    for i in range(3):
        rec = r(0x0DB2 + i * 16, 16)
        if rec != b"\xff" * 16:
            records.append(decode_crash_record(i + 1, rec))
    f["crash_records"] = records

    byte = g(0x0FB7)
    f["stop_reasons"] = {
        "byte": "%02X" % byte,
        "happened": [{"bit": b, "text": STOP_REASONS[b]} for b in range(8) if not byte & (1 << b)],
    }
    return f


def render(f):
    yn = lambda v: "yes" if v else "no"
    coded = lambda v: "coded" if v else "not coded"
    out = ["BMW E36/Z3 ZAE2 airbag module - EEPROM read-out", ""]

    i = f["identity"]
    out += ["Identity",
            "  part number   : %s  (BMW %s)" % (i["part_number"], i["bmw_part_number"]),
            "  build         : week %s / year %s" % (i["build_week"], i["build_year"]),
            "  software      : %s" % i["software"],
            "  coding date   : %s (series %s)" % (i["coding_date"], i["coding_series"]),
            ""]

    lock = f["lock"]
    if not lock["set"]:
        text = "NOT SET - 'not finished', warning lamp forced on"
    else:
        text = "SET (crash records are protected)"
        if lock["stamp"] != "00 00 00":
            text += ", unusual stamp %s" % lock["stamp"]
    d = f["diagnosis_enable"]
    out += ["Lock            : %s" % text,
            "Diagnosis enable: %s" % ("yes (0DE5 = 03)" if d["enabled"] else "NO (0DE5 = %s)" % d["byte"]),
            ""]

    out.append("Copies (each block is stored twice)")
    for name, c in f["copies"].items():
        out.append("  %-17s: %s" % (name, "equal" if c["equal"] else
                                    "DIFFER -> module uses its ROM default for this block, fault C3"))
    out.append("")

    cp = f["crash_parameters"]
    out.append("Crash parameters")
    for n, c in enumerate(cp["copies"], 1):
        out.append("  copy %d checksum : %s (sum %s, stored %s)" %
                   (n, "OK" if c["ok"] else "BAD", c["sum"], c["stored"]))
    if cp["never_coded"]:
        out.append("  NEVER CODED: the module ignores the crash result, so it does not fire")
    out.append("")

    e = f["equipment"]
    out.append("Equipment (flags %s)" % e["flags"])
    if not f["copies"]["equipment flags"]["equal"]:
        out.append("  copy 2 is %s. The lines below decode copy 1. The module uses %s." %
                   (e["copy_2"], e["in_use"]))
    out += ["  circuits fitted   : %s" % (", ".join(e["circuits_fitted"]) or "none"),
            "  airbag level      : %s" % ("US (low threshold)" if e["airbag_level"] == "us"
                                          else "ECE (high threshold)"),
            "  seat-occupancy mat: %s" % coded(e["seat_mat_coded"]),
            "  child-seat (SBE)  : %s" % coded(e["child_seat_coded"]),
            "  driver buckle sw  : %s" % coded(e["driver_buckle_coded"]),
            "  passenger buckle  : %s" % coded(e["passenger_buckle_coded"]),
            "  side airbags      : %s" % (", ".join(e["side_airbags_coded"]) + " (no code reads these)"
                                          if e["side_airbags_coded"] else "none"),
            ""]

    j = f["job_mask"]
    out.append("Self-test jobs (mask %s, in use %s)" % (j["mask"], j["in_use"]))
    out.append("  off: %s" % (", ".join(x["job"] for x in j["jobs_off"]) or "none"))
    for x in j["jobs_off"]:
        if x["note"]:
            out.append("    job %s: %s" % (x["job"], x["note"]))
    out.append("")

    a = f["accelerometers"]
    out += ["Accelerometers",
            "  gain  : #1 %.2f   #2 %.2f  (128 = 1.00)" % (a["gain_1"], a["gain_2"]),
            "  zero  : #1 %s     #2 %s" % (a["zero_1"], a["zero_2"])]
    if "serials" in f:
        s = f["serials"]
        out += ["  serials: #1 %s  #2 %s" % (s["accelerometer_1"] or "-", s["accelerometer_2"] or "-"),
                "  lot code: %s" % (s["lot_code"] or "-"),
                "  (PRIVATE: do not post the two lines above)"]
    out.append("")

    t = f["operating_time"]
    out += ["Operating time  : %s" % ("unknown (bad pointer or empty counter)" if t is None else
                                      span(t["seconds"])),
            ""]

    out.append("Fault memory (10 places)")
    for x in f["faults"]:
        out.append("  [%s] %s  x%d  %s" % (x["code"], x["text"], x["count"],
                                           "PRESENT now" if x["present"] else "gone"))
        out.append("       first seen at %s%s" %
                   (span(x["first_seen_seconds"]),
                    "" if x["present"] else ", gone at %s" % span(x["gone_seconds"])))
        out.append("       class %s, lamp: %s" % (x["class"], x["lamp"]))
    if not f["faults"]:
        out.append("  empty - no stored faults")
    out.append("")

    out.append("Crash records (3 places)")
    for c in f["crash_records"]:
        out.append("  record %d" % c["number"])
        out.append("    at operating time : %s" % span(c["operating_seconds"]))
        plan = ", ".join("%s (level %d)" % (x["circuit"], x["level"]) for x in c["fires"])
        out.append("    fire plan %s      : %s" % (c["fire_plan"], plan or "no circuit"))
        if c["fire_plan_unknown_bits"] != "00":
            out.append("    unknown plan bits : %s" % c["fire_plan_unknown_bits"])
        if not c["complete_mark"]:
            out.append("    INCOMPLETE: no complete mark, so bytes 4-14 are not decoded")
        else:
            ms = lambda v: "%d ms" % v if v else "0 (not reached, or under 1 ms)"
            out += ["    to level 1        : %s" % ms(c["ms_to_level_1"]),
                    "    to level 2        : %s" % ms(c["ms_to_level_2"]),
                    "    to level 3        : %s" % ms(c["ms_to_level_3"]),
                    "    rear impact       : %s" % yn(c["rear_impact"]),
                    "    side bags L / R   : %s / %s" % (yn(c["side_bag_left"]), yn(c["side_bag_right"])),
                    "    input 1006.6 after: %s" % ms(c["ms_to_input_1006_6"]),
                    "    current time      : driver airbag %d ms, passenger airbag %d ms" %
                    (c["ms_current_driver_airbag"], c["ms_current_passenger_airbag"]),
                    "    flags %s          : %s" % (c["flags_byte"], "; ".join(c["flags"]) or "none")]
        out.append("    complete mark %s, end mark %s" % (yn(c["complete_mark"]), yn(c["end_mark"])))
    if not f["crash_records"]:
        out.append("  empty - no crash record is stored")
    else:
        out.append("  Times are the low byte only (0-255 ms).")
    out.append("")

    s = f["stop_reasons"]
    out.append("Stop reasons (0FB7 = %s, history without a date)" % s["byte"])
    for x in s["happened"]:
        out.append("  bit %d: %s" % (x["bit"], x["text"]))
    if not s["happened"]:
        out.append("  none recorded")
    return "\n".join(out)


COMMANDS = """commands:
  scan.py -help                      this help
  scan.py                            read-out of dump/eeprom.bin
  scan.py module.bin                 read-out: identity, coding, checksums, faults,
                                     crash records, stop reasons
  scan.py module.bin -forensics      what the module went through: operating time,
                                     each crash, what fired, faults before and after,
                                     signs of editing
  scan.py module.bin -rebuild        the forensics report, with crash pulses fitted
                                     to each record (needs program.bin and eeprom.bin
                                     in the dump folder)
  scan.py module.bin -json           the facts as JSON; with -rebuild also the fit
  scan.py module.bin -serials        read-out with the serial numbers (do not post)

other tools, each with -help:
  firetask.py      run a made-up crash until the firmware writes its crash record
  crashsim.py      run the crash calculation on made-up pulses
  sweep.py         many pulses, result in sweep.json
  charts.py        draw the two crash figures
  make_sample.py   build a made-up EEPROM image and the two sample texts
  emu11.py         check the emulator against your RAM dump
"""


def main(argv=None):
    p = argparse.ArgumentParser(add_help=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Read a ZAE2 airbag EEPROM dump and print it in plain words.\n"
                    "Read-only and offline. The chassis number is never printed.",
        epilog=COMMANDS)
    p.add_argument("-help", "-h", action="help", help="show this help and exit")
    p.add_argument("path", nargs="?", default=DEFAULT_DUMP,
                   help="640-byte EEPROM image, 0D80-0FFF (default: <repo>/dump/eeprom.bin)")
    p.add_argument("-json", action="store_true", help="print the same facts as JSON")
    p.add_argument("-serials", action="store_true",
                   help="also print accelerometer serial numbers and lot code (private)")
    p.add_argument("-forensics", action="store_true",
                   help="tell what the module went through: life, crashes, faults, checks")
    p.add_argument("-rebuild", action="store_true",
                   help="the forensics report with crash pulses fitted to each record. Runs your "
                        "own program.bin from the dump folder (eeprom.bin too); about 20 s per record")
    args = p.parse_args(argv)
    try:
        with open(args.path, "rb") as fh:
            data = fh.read(SIZE + 1)
    except OSError as e:
        sys.exit("error: cannot read %s: %s\nFor the commands: scan.py -help" % (args.path, e.strerror))
    if len(data) != SIZE:
        sys.exit("error: the dump must be exactly %d bytes (0D80-0FFF)" % SIZE)
    facts = analyse(data, load_fault_codes(), serials=args.serials)
    fits = []
    if args.rebuild:
        import rebuild
        try:
            for c in facts["crash_records"]:
                fits.append((c["number"], rebuild.fit(c, data, None if args.json else rebuild.progress_to_stderr)))
        except RuntimeError as e:          # only the emulator raises it here
            from emu11 import stopped
            stopped(e)
    if args.json:
        if fits:
            facts["rebuild"] = {str(n): r for n, r in fits}
        print(json.dumps(facts, indent=2))
    elif args.forensics or args.rebuild:
        import forensics
        lines = forensics.tell(facts)
        if fits:
            import rebuild
            lines = lines[:-1] + ["REBUILD (an estimate: see tools/rebuild.py for the limits)"]
            for n, r in fits:
                lines += rebuild.render(n, r) + [""]
        elif args.rebuild:
            lines = lines[:-1] + ["REBUILD", "No crash record to fit."]
        print("\n".join(lines))
    else:
        print(render(facts))


if __name__ == "__main__":
    main()
