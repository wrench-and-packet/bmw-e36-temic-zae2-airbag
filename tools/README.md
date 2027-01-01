# Tools

Offline helpers for dumps (memory copies) of a module that you have read yourself. All are **read-only or offline**.

- Nothing here contains BMW code.
- Nothing here writes a module or talks to a module.
- `emu11.py` and `crashsim.py` RUN the program from your own dump. `sweep.py` and `charts.py` do it through `crashsim.py`.

You need Python 3 and nothing else. Put your own dump in [`../dump/`](../dump/) first (see its README). The tools work from any folder.

| Tool | Reads | What it does | Usage |
|---|---|---|---|
| `scan.py` | `eeprom.bin`, `data/fault-codes.csv` | Decodes an EEPROM dump: identity, coding, redundant copies, checksums, faults, crash records and stop reasons | `python3 tools/scan.py [eeprom.bin] [--json] [--serials]` |
| `make_sample.py` | nothing | Builds a made-up EEPROM image and [`sample-output.txt`](sample-output.txt) | `python3 tools/make_sample.py` |
| `emu11.py` | `eeprom.bin`, `program.bin`, `ram.bin` | Small 68HC11 CPU emulator (no timers, interrupts or serial). Run alone, it checks itself against your RAM | `python3 tools/emu11.py` |
| `crashsim.py` | `eeprom.bin`, `program.bin`, `ram.bin` | Runs the module's crash calculation on made-up acceleration curves | `python3 tools/crashsim.py` |
| `sweep.py` | `eeprom.bin`, `program.bin`, `ram.bin` | Runs many made-up pulses and stores the result in `sweep.json` | `python3 tools/sweep.py` |
| `charts.py` | the same, and `sweep.json` | Draws `crash-curves.svg` and `crash-map.svg` into the dump folder | `python3 tools/charts.py [--out DIR]` |

## What is safe to post

- The default output of `scan.py` is safe to post. It never prints the chassis number.
- `--serials` adds the accelerometer serial numbers and the lot code. Do not post that output.
- Never post your dump files.

## Another dump folder

- `scan.py` takes the path of the EEPROM file.
- The other tools read the environment variable `ZAE2_DUMP` (a folder).

## Tests

No dump is needed. From the repository root:

```
python3 -m unittest discover -s tools
```

After a change to the output of `scan.py`, run `make_sample.py` again. A test compares `sample-output.txt`.

There is no disassembler here.
