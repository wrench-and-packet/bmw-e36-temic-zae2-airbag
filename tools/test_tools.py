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
        f = json.loads(self.run_scan(make_sample.build(), "--json"))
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

    def test_private_fields(self):
        data = bytearray(make_sample.build())
        data[0x0FF3 - scan.BASE:0x0FF3 - scan.BASE + 7] = b"QQ77777"
        data[0x0F4B - scan.BASE:0x0F4B - scan.BASE + 8] = b"SERIAL01"
        for args in ((), ("--json",), ("--serials",), ("--serials", "--json")):
            out = self.run_scan(bytes(data), *args)
            self.assertNotIn("QQ77777", out)
            self.assertNotIn("51 51 37", out)
            self.assertEqual("SERIAL01" in out, "--serials" in args)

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


class FaultCodes(unittest.TestCase):
    def test_codes_unique(self):
        with open(scan.CODES_CSV, newline="", encoding="utf-8") as f:
            codes = [int(row["code"], 16) for row in csv.DictReader(f)]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertGreater(len(codes), 100)


if __name__ == "__main__":
    unittest.main()
