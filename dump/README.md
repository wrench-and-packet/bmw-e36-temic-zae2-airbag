# Your own memory dump goes here

The tools read raw binary files that you make from **your** module. Nothing is shipped.

| File | From | Size | Used by |
|---|---|---|---|
| `eeprom.bin` | the serial EEPROM, `0D80`-`0FFF` (coding, calibration, faults, crash records) | 640 bytes | `scan.py`, `emu11.py`, `crashsim.py`, `firetask.py`, `sweep.py`, `charts.py`, `scan.py -rebuild` |
| `program.bin` | the program ROM, `A000`-`FFFF` | 24576 bytes | `emu11.py`, `crashsim.py`, `firetask.py`, `sweep.py`, `charts.py`, `scan.py -rebuild` (through `rebuild.py`) |
| `ram.bin` | an internal-RAM snapshot, from address `0000` | 768 bytes | `emu11.py` and `crashsim.py`, when run alone |

- A file of another size is refused.
- `emu11.py` and `crashsim.py` RUN the program from your own dump.
- Nothing here contains BMW code, writes a module or talks to a module.
- How you read these files depends on your hardware. No dumping tool is provided.
- Everything in this folder except this page is git-ignored. Never commit or post it: it holds BMW's program and your chassis number.
- Without a dump, `python3 tools/make_sample.py` makes a made-up `sample-eeprom.bin` for `scan.py`.
