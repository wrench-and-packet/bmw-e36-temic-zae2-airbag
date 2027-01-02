#!/usr/bin/env python3
"""Build a SYNTHETIC 640-byte EEPROM image with made-up values, and the scan output of it.

No byte comes from a real module's memory, except the public identity fields
(part 8374798, software 38). Use it to try scan.py without a dump. It is not for
any module: never write it to one.

Writes dump/sample-eeprom.bin (git-ignored), tools/sample-output.txt and
tools/sample-forensics.txt (the report of scan.py -forensics).
"""
import argparse
import os

import scan

HERE = os.path.dirname(os.path.realpath(__file__))
SEC_PER_HOUR = 3600


def build():
    m = bytearray([0xFF]) * scan.SIZE

    def put(a, bs):
        m[a - scan.BASE:a - scan.BASE + len(bs)] = bytes(bs)

    # identity: part number and software are public; week 01 / year 99 are made up
    put(0x0FDD, [0x88, 0x37, 0x47, 0x98, 0, 0, 0, 0, 0x01, 0x99, 0, 0x38])
    put(0x0FE9, [0x04, 0x01, 0x01, 0x99, 0, 0, 0, 0, 0, 0])   # series, made-up date
    put(0x0FF3, [0] * 10)                                     # chassis number: all 00

    put(0x0DE2, [0, 0, 0])                                    # lock set
    put(0x0DE5, [0x03])                                       # diagnosis on

    for a in (0x0E51, 0x0E54):
        put(a, [0x3F, 0x81, 0x00])                            # buckles, mat, child seat
    for a in (0x0E60, 0x0E64):
        put(a, [0xFF, 0xFF, 0xF7, 0x03])                      # only job 13 off

    params = [1] + [0] * 77                                   # made-up crash parameters
    total = sum(params) & 0xFFFF
    for a in (0x0E6A, 0x0EBA):
        put(a, params + [total >> 8, total & 0xFF])

    calib = [0x40, 0xC0] * 4 + [0xFF] * 8 + [0x80, 0x80, 0x80, 0x80] + [0x40, 0x00, 0x50, 0x00] \
        + [0x50, 0xD0] + [0xFF] * 4 + [0x90]
    assert len(calib) == 31
    for a in (0x0F0B, 0x0F2B):
        put(a, calib)

    put(0x0F4B, b"00000000")                                  # serial numbers: made up
    put(0x0F55, b"00000000")
    put(0x0FBF, b"0000000000")                                # lot code: made up

    put(0x0E50, [0x04])                                       # counter pointer
    put(0x0E36 + 4, (1000 * SEC_PER_HOUR).to_bytes(4, "big"))

    def t3(hours):
        return (hours * SEC_PER_HOUR).to_bytes(3, "big")

    put(0x0DE6, bytes([0x16, 3]) + t3(200) + t3(201))         # gone: resistance low, circuit 1
    put(0x0DEE, bytes([0x3C, 1]) + t3(900) + b"\xff\xff\xff")  # present: seat mat

    rec = [0x3C]                                              # fire plan: tensioners + airbags
    rec += list((500 * SEC_PER_HOUR // 2).to_bytes(3, "big"))  # counter / 2
    rec += [12, 20, 25, 0, 0, 0, 5, 6, 6, 0x20, 0xAA, 0x01]
    assert len(rec) == 16
    put(0x0DB2, rec)

    put(0x0FB7, [0xFD])                                       # made up: bit 1 cleared
    return bytes(m)


def sample_text(data):
    return scan.render(scan.analyse(data, scan.load_fault_codes())) + "\n"


def forensics_text(data):
    import forensics
    return "\n".join(forensics.tell(scan.analyse(data, scan.load_fault_codes()))) + "\n"


def main():
    p = argparse.ArgumentParser(add_help=False, description="Build a made-up EEPROM image and its scan output.")
    p.add_argument("-help", "-h", action="help", help="show this help and exit")
    p.add_argument("-image", default=os.path.join(scan.ROOT, "dump", "sample-eeprom.bin"),
                   help="where to write the image")
    p.add_argument("-text", default=os.path.join(HERE, "sample-output.txt"),
                   help="where to write the scan output")
    p.add_argument("-report", default=os.path.join(HERE, "sample-forensics.txt"),
                   help="where to write the forensics report")
    args = p.parse_args()
    data = build()
    os.makedirs(os.path.dirname(os.path.abspath(args.image)), exist_ok=True)
    with open(args.image, "wb") as f:
        f.write(data)
    with open(args.text, "w", encoding="ascii", newline="\n") as f:
        f.write(sample_text(data))
    with open(args.report, "w", encoding="ascii", newline="\n") as f:
        f.write(forensics_text(data))
    print("wrote %s, %s and %s" % (args.image, args.text, args.report))


if __name__ == "__main__":
    main()
