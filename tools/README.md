# Tools

Offline helpers for dumps (memory copies) of a module that you have read yourself. All are **read-only or offline**.

- Nothing here contains BMW code.
- Nothing here writes a module or talks to a module.
- `emu11.py` and `crashsim.py` RUN the program from your own dump. `sweep.py`, `charts.py`, `firetask.py` and `scan.py -rebuild` do it through `crashsim.py`.

Every tool has `-help` and `-h`. A dump file of the wrong size, or a program the emulator cannot run, gives one `error:` line.

You need Python 3 and nothing else. Put your own dump in [`../dump/`](../dump/) first (see its README). The tools work from any folder.

| Tool | Reads | What it does | Usage |
|---|---|---|---|
| `scan.py` | `eeprom.bin`, `data/fault-codes.csv` | Decodes an EEPROM dump: identity, coding, redundant copies, checksums, faults, crash records and stop reasons. With `-forensics` it tells what the module went through. With `-rebuild` it also fits crash pulses to each record | `python3 tools/scan.py [eeprom.bin] [-json] [-serials] [-forensics] [-rebuild]` |
| `forensics.py` | nothing | The text of `-forensics`: life, each crash, faults before and after, signs of editing. Used by `scan.py` | - |
| `rebuild.py` | `program.bin`, `eeprom.bin`, and the EEPROM given to `scan.py` | The fit of `-rebuild`: runs the crash calculation on a family of pulses and keeps those that give the stored times. Used by `scan.py` | - |
| `firetask.py` | `eeprom.bin`, `program.bin` | Runs a whole made-up crash, fire task included, until the program has written its crash record into the emulated EEPROM | `python3 tools/firetask.py` |
| `make_sample.py` | nothing | Builds a made-up EEPROM image, [`sample-output.txt`](sample-output.txt) and [`sample-forensics.txt`](sample-forensics.txt) | `python3 tools/make_sample.py` |
| `emu11.py` | `eeprom.bin`, `program.bin`, `ram.bin` | Small 68HC11 CPU emulator (no timers, interrupts or serial). Run alone, it checks itself against your RAM | `python3 tools/emu11.py` |
| `crashsim.py` | `eeprom.bin`, `program.bin`; `ram.bin` when run alone | Runs the module's crash calculation on made-up acceleration curves | `python3 tools/crashsim.py` |
| `sweep.py` | `eeprom.bin`, `program.bin` | Runs many made-up pulses and stores the result in `sweep.json` | `python3 tools/sweep.py [-out FILE]` |
| `charts.py` | the same, and `sweep.json` | Draws `crash-curves.svg` and `crash-map.svg` into the dump folder | `python3 tools/charts.py [-out DIR] [-sweep FILE]` |

## Forensics of a used module

A module from a breaker often comes from a crashed car. Read its EEPROM (640 bytes, `0D80`-`0FFF`) and run:

```
python3 tools/scan.py other-module.bin -forensics
python3 tools/scan.py other-module.bin -forensics -rebuild
```

| Part of the report | From | How sure |
|---|---|---|
| Hours of operation, and the hours after each crash | Operating counter, bytes 1-3 of the record | Certain. The counter is saved at power-off and every 582 h |
| Kind of crash, highest level, what was commanded | Bytes 0, 4-7 | Certain |
| Whether each airbag got its pulse | Bytes 10-13: the pulse is counted only while input `1006.6` (likely the mechanical safing sensor) is active | Certain for the count. That the contact carries the igniter current is likely |
| Power lost during the crash | A record without its marks in bytes 14 and 15 | Certain for the order of the writes |
| Faults before and after the crash | Fault memory, time of first appearance | Certain within 4660 h |
| Cleared fault memory, edited records | Records out of order, fired airbags with no open-circuit fault, fault C2 with no cause | An estimate |
| Deceleration and speed change (`-rebuild`) | Fitted pulses | An estimate with a wide range. See `rebuild.py` |

`-rebuild` needs `program.bin` (and an `eeprom.bin`) of a module with the same software (38) in the dump folder. It uses the crash settings and the calibration of the EEPROM under test. It takes about 20 s per record.

[`sample-forensics.txt`](sample-forensics.txt) is the report for the made-up image of `make_sample.py`.

No record of a real crash has been read yet. The byte meanings are checked against records that the module's own program wrote in the emulator (`firetask.py`).

## What is safe to post

- The default output of `scan.py` is safe to post, also with `-forensics` and `-rebuild`. It never prints the chassis number.
- `-serials` adds the accelerometer serial numbers and the lot code. Do not post that output.
- Never post your dump files.

## Another dump folder

- `scan.py` takes the path of the EEPROM file.
- The other tools read the environment variable `ZAE2_DUMP` (a folder).

## Tests

No dump is needed. From the repository root:

```
python3 -m unittest discover -s tools
```

After a change to the output of `scan.py` or `forensics.py`, run `make_sample.py` again. Tests compare `sample-output.txt` and `sample-forensics.txt`.

There is no disassembler here.
