# Data tables

The same facts as in the [docs](../docs/), in a form that programs can read. Licence: CC-BY-4.0, like the docs.

| File | Content | Source page |
|---|---|---|
| `fault-codes.csv` | Every fault code: code (hex), subject, meaning, class, lamp behaviour, group and mask in the fault read answer (`04`), byte (decimal) and mask in the status answer (`0B`). `scan.py` reads it. | [Diagnosis](../docs/04-diagnosis.md) |
| `eeprom-map.csv` | The 640 bytes `0D80`-`0FFF`: start, end, content, meaning, confidence. No values of any car. | [Settings and memory](../docs/03-settings-memory.md) |
| `crash-settings.csv` | Every byte of the 80-byte crash set: EEPROM and RAM address, value in the studied car, in BMW set `e36_15ms` and in the ROM default, where it is used, meaning, level. | [Crash detection](../docs/02-crash-detection.md) |

- **Class `unknown`** means that the docs do not give a class for the code.
- **Confidence and level:** `certain` means read from the code. `likely` means inferred.
- **Change both.** When you change a table here, change the docs page too.
