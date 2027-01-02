"""Tests for the offline tools. No real dump is needed.

Run from the repository root:  python3 -m unittest discover -s tools
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

import make_sample
import scan
import forensics

HERE = os.path.dirname(os.path.realpath(__file__))
SCAN = os.path.join(HERE, "scan.py")


class ScanSample(unittest.TestCase):
    def run_scan(self, data, *args):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "sample.bin")
            with open(path, "wb") as f:
                f.write(data)
            # run from another folder: paths must not depend on it
            return subprocess.run([sys.executable, SCAN, path] + list(args), cwd=d,
                                  check=True, capture_output=True, text=True).stdout

    def test_facts(self):
        f = json.loads(self.run_scan(make_sample.build(), "-json"))
        self.assertEqual(f["identity"]["bmw_part_number"], "8374798")
        self.assertTrue(all(c["equal"] for c in f["copies"].values()))
        self.assertTrue(all(c["ok"] for c in f["crash_parameters"]["copies"]))
        self.assertFalse(f["crash_parameters"]["never_coded"])
        self.assertEqual([x["present"] for x in f["faults"]], [False, True])
        self.assertEqual(f["faults"][0]["gone_hours"], 201.0)
        rec = f["crash_records"][0]
        self.assertEqual(rec["operating_hours"], 500.0)
        self.assertEqual(rec["ms_to_level_1"], 12)
        self.assertTrue(rec["complete_mark"])
        self.assertEqual([x["bit"] for x in f["stop_reasons"]["happened"]], [1])
        self.assertEqual([x["job"] for x in f["job_mask"]["jobs_off"]], ["13"])
        self.assertNotIn("serials", f)

    def test_help_lists_the_commands(self):
        out = subprocess.run([sys.executable, SCAN, "-help"], check=True, capture_output=True, text=True).stdout
        for word in ("commands:", "-forensics", "-rebuild", "-json", "-serials", "firetask.py"):
            self.assertIn(word, out)
        self.assertNotIn("--", out)

    def test_private_fields(self):
        data = bytearray(make_sample.build())
        data[0x0FF3 - scan.BASE:0x0FF3 - scan.BASE + 7] = b"QQ77777"
        data[0x0F4B - scan.BASE:0x0F4B - scan.BASE + 8] = b"SERIAL01"
        for args in ((), ("-json",), ("-serials",), ("-serials", "-json"), ("-forensics",)):
            out = self.run_scan(bytes(data), *args)
            self.assertNotIn("QQ77777", out)
            self.assertNotIn("51 51 37", out)
            self.assertEqual("SERIAL01" in out, "-serials" in args)

    def test_copies_differ_and_never_coded(self):
        data = bytearray(make_sample.build())
        data[0x0E54 - scan.BASE] ^= 1
        for a in (0x0EB8, 0x0F08):
            data[a - scan.BASE:a - scan.BASE + 2] = b"\xff\xff"
        out = self.run_scan(bytes(data))
        self.assertIn("DIFFER", out)
        self.assertIn("NEVER CODED", out)

    def test_sample_output_is_current(self):
        with open(os.path.join(HERE, "sample-output.txt"), encoding="ascii") as f:
            self.assertEqual(f.read(), make_sample.sample_text(make_sample.build()))


def run_tool(name, *args, dump=None):
    """a tool with its own dump folder: empty, or the files in dump (name -> length)"""
    with tempfile.TemporaryDirectory() as d:
        for n, size in (dump or {}).items():
            with open(os.path.join(d, n), "wb") as f:
                f.write(bytes(size))
        return subprocess.run([sys.executable, os.path.join(HERE, name)] + list(args), cwd=d,
                              env=dict(os.environ, ZAE2_DUMP=d), capture_output=True, text=True, timeout=60)


GOOD_SIZES = {"eeprom.bin": 640, "program.bin": 24576, "ram.bin": 768}


class CommandLine(unittest.TestCase):
    def test_help_needs_no_dump(self):
        tools = sorted(n for n in os.listdir(HERE) if n.endswith(".py") and n != "test_tools.py")
        self.assertIn("emu11.py", tools)
        for name in tools:
            for opt in ("-help", "-h"):
                with self.subTest(tool=name, option=opt):
                    r = run_tool(name, opt)
                    self.assertEqual((r.returncode, r.stderr), (0, ""))
                    self.assertIn("usage:", r.stdout)

    def test_wrong_size_dump(self):
        for tool, bad in (("emu11.py", "program.bin"), ("emu11.py", "ram.bin"), ("crashsim.py", "eeprom.bin"),
                          ("crashsim.py", "ram.bin"), ("firetask.py", "program.bin"),
                          ("sweep.py", "program.bin"), ("charts.py", "program.bin")):
            for size in (GOOD_SIZES[bad] - 1, GOOD_SIZES[bad] + 1):
                with self.subTest(tool=tool, file=bad, size=size):
                    dump = dict(GOOD_SIZES, **{bad: size})
                    if tool == "charts.py":
                        dump["sweep.json"] = 0
                    r = run_tool(tool, dump=dump)
                    self.assertEqual(r.returncode, 1)
                    self.assertEqual(len(r.stderr.splitlines()), 1, r.stderr)
                    self.assertIn("error:", r.stderr)
                    self.assertIn("%s is %d bytes, it must be exactly %d" % (bad, size, GOOD_SIZES[bad]), r.stderr)

    def test_emulator_stop_is_one_line(self):
        # right sizes, all zero bytes: not a program
        with tempfile.TemporaryDirectory() as d:
            image = os.path.join(d, "records.bin")
            with open(image, "wb") as f:
                f.write(with_records("hard"))
            runs = [run_tool(t, dump=GOOD_SIZES) for t in ("emu11.py", "crashsim.py", "firetask.py")]
            runs.append(run_tool("scan.py", image, "-rebuild", dump=GOOD_SIZES))
        for r in runs:
            with self.subTest(args=r.args[1:]):
                self.assertEqual(r.returncode, 1)
                self.assertNotIn("Traceback", r.stderr)
                self.assertIn("error: the emulator stopped", r.stderr)


class ForensicsSample(unittest.TestCase):
    def test_sample_report_is_current(self):
        with open(os.path.join(HERE, "sample-forensics.txt"), encoding="ascii") as f:
            self.assertEqual(f.read(), make_sample.forensics_text(make_sample.build()))


class FaultCodes(unittest.TestCase):
    def test_codes_unique(self):
        with open(scan.CODES_CSV, newline="", encoding="utf-8") as f:
            codes = [int(row["code"], 16) for row in csv.DictReader(f)]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertGreater(len(codes), 100)


# Crash records written by the module's own program in the emulator (firetask.py), for
# half sine-squared pulses on both sensors. Bytes 1-3 are the counter and vary.
FIRMWARE_RECORDS = {
    "hard": "3c 1b 77 40 02 02 02 00 00 00 00 06 06 20 aa 01",        # peak 50 counts, 80 ms
    "soft": "3c 1b 77 40 03 03 08 00 00 00 00 06 06 20 aa 01",        # peak 25, 100 ms
    "tensioners": "3c 1b 77 40 05 06 00 00 00 00 00 00 00 20 aa 01",  # peak 20, 120 ms
    "rear": "3c 1b 77 40 00 00 00 aa 00 00 ff 00 00 20 aa 01",        # peak -60, 80 ms
    "no safing": "3c 1b 77 40 02 02 02 00 00 00 ff 00 00 2f aa 01",   # input 1006.6 never active
    "late safing": "3c 1b 77 40 02 02 02 00 00 00 0d 06 06 2c aa 01",
}


def with_records(*names, base=None):
    data = bytearray(base or make_sample.build())
    data[0x0DB2 - scan.BASE:0x0DE2 - scan.BASE] = b"\xff" * 48
    for i, n in enumerate(names):
        rec = bytes.fromhex(FIRMWARE_RECORDS.get(n, n))
        data[0x0DB2 - scan.BASE + 16 * i:0x0DB2 - scan.BASE + 16 * i + len(rec)] = rec
    return bytes(data)


def told(data):
    return "\n".join(forensics.tell(scan.analyse(data, scan.load_fault_codes())))


class Forensics(unittest.TestCase):
    def test_sample(self):
        t = told(make_sample.build())
        self.assertIn("Crash 1, at 20 d 20 h of operation. The module had supply for 20 d 20 h after it", t)
        self.assertIn("Driver airbag: full pulse", t)
        self.assertIn("12 d 12 h before crash 1, gone before it", t)
        self.assertIn("16 d 16 h after crash 1", t)
        self.assertIn("The fault memory was cleared after the crash", t)

    def test_span(self):
        self.assertEqual(scan.span(12455974), "144 d 3 h 59 min 34 s")
        self.assertEqual(scan.span(95), "1 min 35 s")
        self.assertEqual(scan.span(3600), "1 h")
        self.assertEqual(scan.span(0), "0 s")

    def test_firmware_records(self):
        t = told(with_records("hard"))
        self.assertIn("Highest level reached: 3", t)
        self.assertIn("very fast build-up", t)
        t = told(with_records("tensioners"))
        self.assertIn("Highest level reached: 2", t)
        self.assertIn("A tensioner-only crash", t)
        self.assertNotIn("airbag: full pulse", t)
        t = told(with_records("rear"))
        self.assertIn("rear impact", t)
        self.assertIn("never became active", t)
        self.assertNotIn("Fired", t)
        t = told(with_records("no safing"))
        self.assertIn("Not fired by this module", t)
        self.assertIn("stores fault C2", t)
        t = told(with_records("late safing"))
        self.assertIn("13 ms after the fire task started", t)
        self.assertIn("ahead of the mechanical one", t)

    def test_time_into_trip(self):
        # record stamp 1b 77 50 = 3 600 032 s, saved counter 3 600 000 s: no save after the crash
        t = told(with_records(FIRMWARE_RECORDS["hard"].replace("1b 77 40", "1b 77 50")))
        self.assertIn("The crash came 32 s after the ignition was switched on", t)
        self.assertNotIn("after the ignition", told(make_sample.build()))

    def test_unfinished_record(self):
        t = told(with_records("3c 1b 77 40"))
        self.assertIn("opened but never finished", t)
        t = told(with_records("3c 1b 77 40 02 02 02 00 00 00 00 06 06 20 aa"))
        self.assertIn("second end mark (byte 15) is missing", t)

    def test_checks(self):
        later = FIRMWARE_RECORDS["hard"].replace("1b 77 40", "1b 77 50")
        self.assertIn("same accident", told(with_records("soft", later)))
        self.assertIn("not in time order", told(with_records(later, "soft")))
        self.assertIn("All 3 record places are used", told(with_records("soft", "soft", "soft")))
        data = bytearray(with_records())
        data[0x0DE2 - scan.BASE:0x0DE5 - scan.BASE] = b"\xff\xff\xff"
        t = told(bytes(data))
        self.assertIn("No crash record is stored", t)
        self.assertIn("The lock is NOT set", t)


HAVE_DUMP = all(os.path.exists(os.path.join(os.environ.get("ZAE2_DUMP") or os.path.join(scan.ROOT, "dump"), n))
                for n in ("eeprom.bin", "program.bin", "ram.bin"))


@unittest.skipUnless(HAVE_DUMP, "needs your own dump (eeprom.bin, program.bin, ram.bin)")
class WithDump(unittest.TestCase):
    """Runs the module's program. The expected values hold for software 38 with crash setting e36_7."""

    def test_program_writes_the_record(self):
        import firetask
        from crashsim import pulse
        ee, f = firetask.crash(pulse(25, 100), pulse(25, 100))
        self.assertTrue(f["done"])
        self.assertEqual(f["record"].hex(" "), FIRMWARE_RECORDS["soft"])
        self.assertEqual([len(b) for t, a, b in f["writes"]], [4, 11, 1])

    def test_rebuild_finds_the_pulse(self):
        import firetask
        import rebuild
        from crashsim import pulse
        ee, f = firetask.crash(pulse(25, 100), pulse(25, 100))
        rec = scan.analyse(ee, scan.load_fault_codes())["crash_records"][-1]
        r = rebuild.fit(rec, ee)
        self.assertTrue(r["fitted"])
        row = [x for x in r["rows"] if x["pulse_ms"] == 100][0]
        self.assertLessEqual(row["peak_counts"][0], 25)
        self.assertGreaterEqual(row["peak_counts"][1], 25)


if __name__ == "__main__":
    unittest.main()
