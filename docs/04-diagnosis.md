# Airbag diagnosis

The airbag module of the BMW Z3 answers a diagnosis tool on one wire. This page covers its commands, its status bytes and its fault codes. The manual of the module is [Airbag module](01-overview.md).

> [!CAUTION]
> The module fires airbags and belt tensioners.
> - Never send a write command (`07`, `09`, `0F`, `81`) to a module.
> - The module has an **undocumented factory/programming mode** on the diagnosis line. It needs no login and no unlock. One diagnosis command stops crash monitoring, so the module will not fire the airbags in a crash; the full mode can rewrite protected memory and run code on the module. **Do not try to enter it, and do not send a module unknown commands or raw text**, above all one fitted in a car. The exact commands are left out of this copy on purpose.

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

## In short

| Item | Value |
|---|---|
| Protocol | BMW DS2, address `A4` |
| Line | 9600 baud, 8 data bits, even parity |
| Frame | Address, length of the whole frame, command, data, check byte (XOR) |
| Answer | The same frame form. The third byte is the status |
| Session | `90` logs in, `9E` keeps the session, `9F` ends it. An idle line or a restart also ends it |

| Status byte | Meaning |
|---|---|
| `A0` | Done |
| `A1` | Busy |
| `A2` | Refused: no login, or the lock is set |
| `B0` | Wrong parameter |
| `B1` | Write or check failed |
| `FF` | Unknown command |

## A worked example

The frames were logged on the diagnosis line of this car. The last byte of a frame is the XOR of all bytes before it.

| Step | The tool sends | The module answers |
|---|---|---|
| Identity | `A4 04 00 A0` | `A4 10 A0 88 37 47 98 02 05 05 00 48 97 24 38 B5` |
| Login | `A4 06 90 FF FF 32` | `A4 04 A0 00` |
| Read coding block 1 | `A4 05 08 01 A8` | `A4 0B A0 01 8F 01 F2 8F 01 F2 0E` |

The request for block 1 is built by the form of the logged request for block 13. The other frames are as logged.

| Bytes of the identity answer | Meaning |
|---|---|
| `A4` | Address of the airbag module |
| `10` | Length of the whole frame: 16 bytes |
| `A0` | Status: done |
| `88 37 47 98` | Part number 8374798. The first digit is not part of it |
| `02` | Hardware 02 |
| `05`, `05`, `00` | Coding index, diagnosis index, bus index |
| `48`, `97` | Made in week 48 of 1997 |
| `24` | Supplier 24: Temic |
| `38` | Software 38 |
| `B5` | Check byte |

The answer for block 1 holds the block number and the two copies of the [equipment flags](03-settings-memory.md#equipment-flags): `8F 01 F2`, twice.

## Commands

An unknown command gets status `FF`. Login is command `90` with `FF FF`; there is no secret. It ends with `9F`, an idle line or a restart.

| Cmd | BMW job | Login | Effect | Writes |
|---|---|---|---|---|
| `00` | `IDENT` | No | 12 bytes from `0FDD` | No |
| `04` | `FS_LESEN` | No | Number of faults and one entry | No |
| `05` | `FS_LOESCHEN` | No | Clears the fault memory. With the lock set it refuses (`A2`) while a fault with internal code `64` or higher is stored | Yes |
| `06` | `SPEICHER_LESEN` | Yes | Reads up to 16 bytes from any address | No |
| `07` | None | Yes | **Writes** up to 19 bytes to EEPROM `0D80`-`0FFF`. With the lock set it refuses addresses below `0DE6` | Yes |
| `08` | `AUSSTATTUNG_LESEN`, `HERSTELLERDATEN_LESEN` | No | Reads coding block 1 to 13 | No |
| `09` | None (coding) | Yes | **Writes** coding block 1 to 13. The lock does not stop it | Yes |
| `0B` | `STATUS_LESEN` | No | 16 bytes of fault bits and the seat and buckle state | No |
| `0E` | `VERRIEGELUNG_LESEN` | No | Reads the lock, `0DE2`-`0DE4` | No |
| `0F` | `VERRIEGELUNG_SCHREIBEN` | Yes | **Sets the lock.** Refused when it is set | Yes |
| `80` | None | Yes | Reads crash record 1 to 3 | No |
| `81` | None | Yes | **Erases and writes the three crash records.** Refused when the lock is set | Yes |
| `90` | `SG_LOGIN` | - | Login | No |
| `9E` | `DIAGNOSE_ERHALTEN` | No | Keeps the session | No |
| `9F` | `DIAGNOSE_ENDE` | No | Ends session and login | No |

- **Factory mode.** The module has an undocumented factory/programming mode on the diagnosis line. It needs no login. One diagnosis command stops crash monitoring, so the module will not fire the airbags in a crash; the full mode can rewrite protected memory and run code on the module. Do not try to enter it, and do not send a module unknown commands or raw text. The exact commands are left out of this copy on purpose.
- **The lock.** It is set on this car (`00 00 00`). It protects the crash records and itself. It does not protect coding, calibration or faults. No command removes it.
- In normal operation only the crash calculation reaches the firing outputs.

## Compared with INPA

INPA uses the script `AIRBAG.IPO`, and EDIABAS uses `ZAE2.PRG`. Neither uses a command that is missing from the table above.

| Commands | In `ZAE2.PRG` | Used by INPA |
|---|---|---|
| `00`, `04`, `05`, `06`, `08`, `0B`, `0E`, `90` | Yes | Yes |
| `0F`, `9E`, `9F` | Yes | No |
| `07`, `09`, `80`, `81` | No | No |

- INPA reads coding blocks 1 and 2 only. No job reads blocks 3 to 13.
- INPA has no screen for the crash records, so a tool user does not see them there.
- The job `STATUS_LESEN` also returns low supply voltage and child seat, which the INPA screen does not show.
- Codes below `64` have a text. Codes from `64` up all read "internal control unit fault".

Command `0B` returns 16 bytes. Byte 15 is the live state:

| Bit | Meaning | RAM |
|---|---|---|
| 0 | Driver belt buckled | `DF.0` |
| 1 | Passenger belt buckled | `DF.2` |
| 6 | Passenger seat occupied | `CF.0` |
| 7 | Child seat | `CF.1` |

## Status bytes

Command `0B` (`STATUS_LESEN`) returns 16 bytes. In bytes 0 to 14 a bit of 1 means good. Byte 15 is the live state. The names come from `ZAE2.PRG`, and the program agrees with them.

| Byte | Subject | Bits |
|---|---|---|
| 0 to 5 | Circuits 0 to 5 | `08` short to battery, `10` short to ground, `20` resistance low, `40` resistance high, `80` fitted but not coded |
| 6, 7 | Circuits 6 and 7, head airbags | As above. BMW gives no names |
| 8, 9 | Not used | No fault maps here |
| 10 | Belt buckles | Driver: `01` short to battery, `02` not readable, `04` short to ground, `08` not plausible. Passenger: `10`, `20`, `40`, `80` in the same order |
| 11 | Side sensors | Left: `01` line, `02` wrong settings, `04` reports a fault, `40` no communication. Right: `08`, `10`, `20`, `80` in the same order |
| 12 | Seat mat | `01` short, `02` open, `04` no communication, `08` short to ground, `10` short to battery, `20` analog leak, `40` analog short, `80` not plausible |
| 13 | Child seat | `01` faulty, `04` no communication, `08` short to ground, `10` short to battery, `20` not plausible |
| 14 | Lamp, supply, child seat analog | `01`, `02`, `04` child seat analog, `08` lamp short to battery, `10` lamp open or short to ground, `20` supply too low |
| 15 | Live state, 1 = yes | `01` driver belt buckled, `02` passenger belt buckled, `40` passenger seat occupied, `80` child seat |

Without coded buckle switches the two belt bits always read 0.

## Fault codes

The codes are the internal codes of the program.

### Igniter circuits

| Circuit | Short to ground | Short to battery | Resistance low | Resistance high | Fitted, not coded | Status byte |
|---|---|---|---|---|---|---|
| 0 Driver airbag | `04` | `05` | `14` | `15` | `24` | 0 |
| 1 Driver tensioner | `06` | `07` | `16` | `17` | `25` | 1 |
| 2 Passenger tensioner | `08` | `09` | `18` | `19` | `26` | 2 |
| 3 Passenger airbag | `0A` | `0B` | `1A` | `1B` | `27` | 3 |
| 4 Left side airbag | `0C` | `0D` | `1C` | `1D` | `28` | 4 |
| 5 Right side airbag | `0E` | `0F` | `1E` | `1F` | `29` | 5 |
| 6 Left head airbag | `10` | `11` | `20` | `21` | `2A` | 6 |
| 7 Right head airbag | `12` | `13` | `22` | `23` | `2B` | 7 |

### Other faults

| Code | Subject | Meaning |
|---|---|---|
| `01`, `02` | Warning lamp | Open or short to ground, short to battery |
| `03` | Supply | Too low |
| `2C`, `2D`, `2E`, `32` | Driver buckle switch | Short to ground, not readable, short to battery, seen but not coded |
| `2F`, `30`, `31`, `33` | Passenger buckle switch | The same four |
| `34`, `35` | Left side sensor | Line, wrong settings |
| `37`, `38` | Right side sensor | Line, wrong settings |
| `3A`, `3B`, `3C`, `3D`, `3E` | Seat mat | Value low, value high, no communication, short to ground, short to battery |
| `3F`, `40` | Seat mat, analog type | Leak, short |
| `41` | Seat mat | Seen but not coded |
| `42`, `43`, `44`, `45` | Child seat | Faulty, no communication, short to ground, short to battery |
| `46`, `47`, `48` | Child seat, analog type | Short to ground, resistance, short to battery |
| `49` | Child seat | Seen but not coded |
| `55`, `56` | Left side sensor | No communication, reports a fault |
| `57`, `58` | Right side sensor | No communication, reports a fault |

### Internal faults

BMW's text for all codes from `64` up is "internal control unit fault". The program tells them apart.

| Code | Test | Meaning |
|---|---|---|
| `64` to `67` | Job `0D` | Accelerometer self-test: outside its limits. Two codes per sensor |
| `68`, `69` + 3 x circuit | Job `04`, off | Discharge test of the measured line of a circuit. Likely its firing capacitor |
| `6A` + 3 x circuit: `6A`, `6D`, `70`, `73` | Job `07` | Level of the same line too low. Likely the voltage of the firing capacitor |
| `80` | Job `03`, off | Charge-up test |
| `82`, `83` | Job `14` | Accelerometer zero point |
| `88` | Jobs `11` (off), `12` | Input `1006.6` |
| `8A`, `9A` | Jobs `09`, `0A`, `0B`, `13` (off) | Output stages |
| `C2` | Job `16` | Crash memory full, or a record with error bits |
| `C3` | Start | Settings: two copies differ, or the checksum is wrong |
| `C4` | Main loop | EEPROM write error |
| `C8` | Job `06` | Clock and timer test |

With the lock set, `FS_LOESCHEN` refuses to clear while a code of `64` or higher is stored.

### How a fault is kept

Each test that fails raises a counter, and each good test lowers it. The fault is stored at a count of 80.

| Step | Value | Code |
|---|---|---|
| Up, per pass of 500 ms | 16. For `01`, `02` and `03`: 2 | `CCBE`-`CCDF` |
| Start value for a fault from the start tests | 79, so the first pass stores it | `CBDE` |
| Highest count | 100. For lamp-while-present faults: 112 | `CCF2`, `CD02` |
| Down, per pass | 4. At 0 the fault is marked as gone | `CD3D` |
| Places | 10 | `CB81` |
| After a clear | The lamp goes off 1 to 1.5 s later. A fault that is still there counts up again from 0 | `C972`-`C991`, simulated |

| Class | Codes | Lamp |
|---|---|---|
| `01` | `04`-`33`, `35`, `38`, `3A`-`49`, `64`-`69`, `80`-`B1`, `C2`, `C3` | On when stored, until the memory is cleared |
| `02` | `34`, `37` | On when stored |
| `08` | `01`, `02` | None |
| `10` | `03`, `55`-`58`, `6A`-`7F`, `C4` | On while present |

The class table of the program is at `F658`. Code `C8` is not in it (its lamp is TBC). The module sends every code from `64` up to the tool as fault location `01` (`C23B`-`C247`), which is why BMW's text is the same for all of them.

The classes come from the real routine (`CA70`), run in an emulator for every code. [Fault entry](03-settings-memory.md#fault-entry) gives the bytes of a stored fault.

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Settings and memory](03-settings-memory.md) | [Contents](../README.md#the-documentation) | Next: [Program](05-program.md)
