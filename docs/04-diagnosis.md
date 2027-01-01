# Airbag diagnosis

The airbag module of the BMW Z3 answers a diagnosis tool (tester) on the K-line (the single diagnosis wire). This page covers its commands, its status bytes and its fault codes. The manual of the module is [Airbag module](01-overview.md).

> [!CAUTION]
> The module fires airbags and belt tensioners.
> - Never send a write command (`07`, `09`, `0F`, `81`) to a module.
> - The module has an **undocumented factory/programming mode** on the diagnosis line. It needs no login and no unlock. One diagnosis command stops crash monitoring, so the module will not fire the airbags in a crash; the full mode can rewrite protected memory and run code on the module. **Do not try to enter it, and do not send a module unknown commands or raw text**, above all one fitted in a car. The exact commands are left out of this copy on purpose.

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

## In short

| Item | Value |
|---|---|
| Protocol | BMW DS2, address `A4` |
| K-line | 9600 baud, 8 data bits, even parity |
| Frame | Address, length of the whole frame, command, data, check byte (XOR) |
| Answer | The same frame form. The third byte is the status |
| Session | `90` logs in, `9E` keeps the session, `9F` ends it. 25 s without a byte on the line, or a reset (a restart of the processor), also ends it |

| Status byte | Meaning |
|---|---|
| `A0` | Done |
| `A1` | Busy |
| `A2` | Refused: no login, or the lock (BMW: Verriegelung) is set |
| `B0` | Wrong parameter |
| `B1` | Write or check failed |
| `FF` | Unknown command |

## The line

| Item | Value | Level |
|---|---|---|
| Wire | K-line, one wire for both directions | Certain |
| Module pin | `X74` pin 9, to the data link connector D100 (the round 20-pin plug in the engine bay). This car has no 16-pin OBD socket | Wiring manual 1998 |
| Pin of D100 | Pin 20 (TXD), white/violet wire. The module has no RXD wire, so it needs no ADS interface | European wiring manual 1998, group 0670.5 |
| Format | 9600 baud, 8 data bits, even parity, 1 stop bit | Certain: baud divider 52 and control byte `12` in the serial set-up |
| Serial registers | `1070`-`1077`, the place of the 68HC11 K series. Status `1074`, data `1077` | Certain |
| How the module listens | It polls the serial port in a slice of about 40 microseconds in each 1 ms. See [the 1 ms task](05-program.md#the-1-ms-task) | Certain |
| Start-up | No answer during start-up and self-test. The diagnosis runs only from the 1 ms task, which starts after them. EEPROM `0DE5` must be `03` | Certain |

### Timing

The firmware holds its diagnosis times as constants at `F4B4`. The calculated values count processor cycles. The measured values come from 37 exchanges logged on this car through a USB adapter, which blurs each value by about 16 ms.

| Item | Value | Level |
|---|---|---|
| End of a request | The module takes a request as complete after 20 ms of silence, not by the length byte | Certain (`F4C7`) |
| Gap between request bytes | Keep it under 20 ms, or the module drops the frame | Certain |
| Fastest request | Send the bytes at least 2 ms apart, start to start. Bytes sent back to back at 9600 baud overrun the polled receiver | Likely, calculated |
| Answer delay | At least 21 to 23 ms. Calculated: 54 to 62 ms for `9E`, `90`, `04`; 61 to 69 ms for `00`; 71 to 80 ms for `08`; 135 to 152 ms for `0B`. Measured: median 78 ms, range 31 to 111 ms | Minimum certain, rest calculated |
| Wait for the EEPROM writer | Commands `00`, `04`, `06`, `08`, `0E` and `80` first wait until the EEPROM writer pauses: 0 to 10 ms more, longer during a write | Certain |
| Busy | After 440 ms without a result the module answers `A1`. Repeat the request | Certain |
| Answer bytes | About 4 ms from start to start. Measured: 3.9 ms | Certain, value calculated |
| Login time-out | 25 s without a byte on the line. Any byte restarts the time, also a byte for another module | Certain (`F4C5`). Not tested on the car |
| Other ends of a login | `9F`, a reset, or a crash trigger | Certain |
| Wrong address, length or check byte | Silence | Certain |
| Valid frame, unknown command | Answer with status `FF` | Certain |

## A worked example

The frames were logged on the K-line of this car. The last byte of a frame is the XOR of all bytes before it.

| Step | The tester sends | The module answers |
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

An unknown command gets status `FF`. Login is command `90` with `FF FF`; there is no secret. It ends with `9F`, after 25 s without a byte on the line, or with a reset.

| Cmd | EDIABAS job | Login | Effect | Writes |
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

## Frame layouts

Every frame is address, length, then command (request) or status (answer), then data, then the check byte. The length counts the whole frame. The check byte is the XOR of all bytes before it. `nn` = one byte.

**Read commands**

| Cmd | Request | Answer on success | Notes |
|---|---|---|---|
| `00` | `A4 04 00 A0` | `A4 10 A0` + 12 bytes + check | The 12 bytes are EEPROM `0FDD`-`0FE8` |
| `04` | `A4 05 04 ii` + check | `ii` = `00`: `A4 05 A0 cc` + check. `ii` = 1 to `cc`: `A4 0E A0` + 10 bytes + check | `cc` = number of stored faults. `ii` above `cc` gives status `B0`. The 10 bytes: `cc`, two location bytes, the repeat count, then two time values of 3 bytes each, in seconds: the time since the fault first appeared, and the time since it went away (`00 00 00` while it is still present). The time values are read from the code; their byte order is likely. No fault frame was logged on this car: its fault memory is empty |
| `06` | `A4 07 06 hh ll nn` + check | `A4` len `A0` + `nn` bytes + check, len = `nn` + 4 | `hh ll` = address, high byte first. `nn` = 1 to `10` (16). More gives `B0`. Needs login |
| `08` | `A4 05 08 bb` + check | `A4` len `A0 bb` + block + check, len = block length + 5 | `bb` = block `01` to `0D`. Other values give `B0`. Block lengths are in the table below |
| `0B` | `A4 04 0B AB` | `A4 14 A0` + 16 bytes + check | See Status bytes |
| `0E` | `A4 04 0E AE` | `A4 07 A0` + 3 bytes + check | The lock, EEPROM `0DE2`-`0DE4` |
| `80` | `A4 05 80 rr` + check | `A4 15 A0 rr` + 16 bytes + check | `rr` = record `01` to `03`. Other values give `B0`. Needs login |
| `90` | `A4 06 90 FF FF 32` | `A4 04 A0 00` | Any other two bytes give `B0` |
| `9E` | `A4 04 9E 3E` | `A4 04 A0 00` | Keeps the session, keeps the login |
| `9F` | `A4 04 9F 3F` | `A4 04 A0 00` | Ends the session and the login |

The frames for `00`, `90`, `08` and `06` were logged on this car (`06` with the two examples below). The other rows are built from the code and were not sent.

**Logged memory reads**

- `A4 07 06 0D 80 10 38` reads 16 bytes at EEPROM `0D80`. Answer: 16 x `FF`.
- `A4 07 06 FF F0 10 BA` reads 16 bytes at `FFF0`. The answer data ends `A8 80 A8 83 A8 86 A8 89 A8 8C A8 8F A0 02 A0 02`: the last interrupt vectors (addresses the processor jumps to on an interrupt).

The write commands `07`, `09`, `0F` and `81` get no frame layout here; their layouts are left out on purpose.

**Coding blocks of command `08`**

| Block | EEPROM | Bytes | Content |
|---|---|---|---|
| 1 | `0E51` | 6 | Equipment flags, two copies |
| 2 | `0FE9` | 10 | Series and coding date |
| 3 to 7 | `0E6A`, `0E7A`, `0E8A`, `0E9A`, `0EAA` | 16 each | Crash parameter set, copy 1 |
| 8 to 12 | `0EBA`, `0ECA`, `0EDA`, `0EEA`, `0EFA` | 16 each | Crash parameter set, copy 2 |
| 13 | `0FF3` | 10 | Chassis number |

**Fault location bytes**

For a code below `64`, command `04` returns a pair of bytes, group and bit mask, from a table in the firmware (the program in the module). The tester turns the pair into its fault text. Examples, certain: code `01` gives `02`, `04`; code `03` gives `03`, `20`; code `04` gives `04`, `08`; code `14` gives `04`, `20`; code `15` gives `04`, `40`. For a code from `64` up it returns group `01` and mask `00`, which is why the tester shows one text for all of them.

### Answer bytes

What the data bytes of each answer mean. The bytes are counted from 0, after the status byte `A0`. "This car" gives the value that was read on this car.

**`00` identity, 12 bytes.** The digits are packed two per byte (BCD).

| Byte | Content | This car |
|---|---|---|
| 0 to 3 | Part number, 7 digits. The first digit of byte 0 is not part of it | `88 37 47 98` = 8374798 |
| 4 | Hardware number | `02` |
| 5 | Coding index | `05` |
| 6 | Diagnosis index | `05` |
| 7 | Bus index | `00` |
| 8, 9 | Week and year of manufacture | `48 97` = week 48 of 1997 |
| 10 | Supplier | `24` = Temic |
| 11 | Software number | `38` |

The byte range is certain. The field names come from BMW's diagnosis data (likely).

**`04` fault read.** With index `00` the answer has 1 byte: the number of stored faults. With index 1 and up it has 10 bytes for that fault.

| Byte | Content | Level |
|---|---|---|
| 0 | Number of stored faults | Certain |
| 1 | Fault location, group. `01` for every code from `64` up | Certain |
| 2 | Fault location, bit mask. `00` for a code from `64` up. Two flag bits are added: `80` when the repeat count is not 0, and `02` when the live fault table does not mark the fault as present | Bits certain. "Not present now" for `02` is likely |
| 3 | Repeat count of the fault entry | Certain |
| 4 to 6 | Seconds since the fault first appeared | Certain, byte order likely |
| 7 to 9 | Seconds since the fault went away. `00 00 00` while it is still present | Certain, byte order likely |

The answer does not hold the internal fault code itself. Read the fault entry with command `06` to get it: see [Fault entry](03-settings-memory.md#fault-entry).

**`05` fault clear, no data.** The answer is `A4 04 A0 00`. Status `A2` means refused: the module is busy, or the lock is set and a code of `64` or higher is stored.

**`06` memory read, `nn` bytes.** The raw bytes from the address upward, lowest address first.

**`08` coding block read.** Byte 0 repeats the block number. The block follows.

| Block | Bytes after the block number | This car |
|---|---|---|
| 1 | 0 to 2: the three equipment flag bytes, copy 1. 3 to 5: copy 2. Bits: [Equipment flags](03-settings-memory.md#equipment-flags) | `8F 01 F2 8F 01 F2` |
| 2 | 0: series. 1 to 3: coding date as day, month, year. 4 to 9: not named | `04` = E36, `15 01 98`, then `00 10 00 00 00 00` |
| 3 to 7 | The crash parameter set, copy 1, 16 bytes per block: offsets 0-15, 16-31, 32-47, 48-63, 64-79. Bytes: [Every crash setting](02-crash-detection.md#every-crash-setting) | BMW set `e36_7` |
| 8 to 12 | The same for copy 2 | Equal to copy 1 |
| 13 | 0 to 4: the last 7 characters of the chassis number, two letters as text and then five digits packed two per byte. 5 to 9: `00` | Not shown |

**`0B` status, 16 bytes.** One bit per fault location, and the live state in byte 15: see [Status bytes](#status-bytes).

**`0E` lock read, 3 bytes.** EEPROM `0DE2`-`0DE4`. `FF FF FF` means not locked. Any other value means locked. This car: `00 00 00`. What the factory writes into the three bytes is not known (likely a stamp at the end of the production line).

**`80` crash record read.** Byte 0 repeats the record number. Then come the 16 bytes of the record: fire plan, time stamp, the ms to each level, the flags and the end marks. Each byte is in [Crash record](03-settings-memory.md#crash-record). 16 x `FF` means that the record is empty, as all three are on this car.

**`90` login, `9E` keep-alive, `9F` end: no data.** The answer is `A4 04 A0 00`.

**Write commands `07`, `09`, `0F`, `81`: no data.** The answer holds only the status: `A0` done, `A2` refused, `B0` wrong parameter, `B1` write or check failed.

**Refusals.** Any command can answer with another status than `A0`: see the status table in [In short](#in-short). The data after such a status has no meaning.

## Reading the memory

1. Log in with `90`. 2. Read with `06` in blocks of 16 bytes. 3. End with `9F`.

| Range | Content | Bytes |
|---|---|---|
| `0000`-`02FF` | RAM | 768 |
| `0D80`-`0FFF` | EEPROM | 640 |
| `A000`-`FFFF` | Firmware (ROM) | 24,576 |

- The EDIABAS jobs for this are `SG_LOGIN` then `SPEICHER_LESEN`. The EDIABAS job takes decimal arguments: address high byte, low byte, count. Example: `13;128;16` reads 16 bytes at `0D80`.
- Read the EEPROM twice and compare. On this car both reads were equal.
- Check the firmware image (a copy of the memory, read out of the module): the word at `A000` is the stored checksum (a sum that shows if the data is intact), `396F` for software 38. The start-up check of the firmware, run on the image, must give the same value.
- Stay inside the three ranges. Command `06` reads any address, also the register block `1000`-`107F`. Reading a register can change the state of the processor (some flags clear when they are read). Do not read there on a fitted module.
- This is how the images behind these pages were read, in the car, on 2027-01-01.
- The tools in this repository read such images. None of them talks to a module.

## Compared with INPA

INPA uses the script `AIRBAG.IPO`, and EDIABAS uses `ZAE2.PRG`. Neither uses a command that is missing from the table above.

| Commands | In `ZAE2.PRG` | Used by INPA |
|---|---|---|
| `00`, `04`, `05`, `06`, `08`, `0B`, `0E`, `90` | Yes | Yes |
| `0F`, `9E`, `9F` | Yes | No |
| `07`, `09`, `80`, `81` | No | No |

- INPA reads coding blocks 1 and 2 only. No EDIABAS job reads blocks 3 to 13.
- INPA has no screen for the crash records, so an INPA user does not see them.
- The EDIABAS job `STATUS_LESEN` also returns low supply voltage and child seat, which the INPA screen does not show.
- Codes below `64` have a text. Codes from `64` up all read "internal control unit fault".

Command `0B` returns 16 bytes. Byte 15 is the live state:

| Bit | Meaning | RAM |
|---|---|---|
| 0 | Driver belt buckled | `DF.0` |
| 1 | Passenger belt buckled | `DF.2` |
| 6 | Passenger seat occupied | `CF.0` |
| 7 | Child seat | `CF.1` |

## Status bytes

Command `0B` (`STATUS_LESEN`) returns 16 data bytes in a frame of 20 bytes (length byte `14`). In bytes 0 to 14 a bit of 1 means good. Byte 15 is the live state. The names come from `ZAE2.PRG`, and the firmware agrees with them.

| Byte | Subject | Bits |
|---|---|---|
| 0 to 5 | Circuits 0 to 5 | `08` short to battery, `10` short to ground, `20` resistance low, `40` resistance high, `80` fitted but not coded |
| 6, 7 | Circuits 6 and 7, head airbags | As above. BMW gives no names |
| 8, 9 | Not used | No fault maps here |
| 10 | Belt buckles | Driver: `01` short to battery, `02` not readable, `04` short to ground, `08` not plausible. Passenger: `10`, `20`, `40`, `80` in the same order |
| 11 | Side sensors | Left: `01` line, `02` wrong settings, `04` reports a fault, `40` no communication. Right: `08`, `10`, `20`, `80` in the same order |
| 12 | Seat occupancy mat (SBE) | `01` short, `02` open, `04` no communication, `08` short to ground, `10` short to battery, `20` analog leak, `40` analog short, `80` not plausible |
| 13 | Child seat | `01` faulty, `04` no communication, `08` short to ground, `10` short to battery, `20` not plausible |
| 14 | SRS warning lamp, supply, child seat analog | `01`, `02`, `04` child seat analog, `08` lamp short to battery, `10` lamp open or short to ground, `20` supply too low |
| 15 | Live state, 1 = yes | `01` driver belt buckled, `02` passenger belt buckled, `40` passenger seat occupied, `80` child seat |

Without coded buckle switches the two belt bits always read 0.

## Fault codes

The codes are the internal codes of the firmware.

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
| `01`, `02` | Lamp | Open or short to ground, short to battery |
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

BMW's text for all codes from `64` up is "internal control unit fault". The firmware tells them apart.

| Code | Test | Meaning |
|---|---|---|
| `64` to `67` | Self-test job `0D` | Accelerometer self-test: outside its limits. Two codes per sensor |
| `68`, `69` + 3 x circuit | Self-test job `04`, off | Discharge test of the measured line of a circuit. Likely its firing capacitor |
| `6A` + 3 x circuit: `6A`, `6D`, `70`, `73` | Self-test job `07` | Level of the same line too low. Likely the voltage of the firing capacitor |
| `80` | Self-test job `03`, off | Charge-up test |
| `82`, `83` | Self-test job `14` | Accelerometer zero point |
| `88` | Self-test jobs `11` (off), `12` | Input `1006.6` |
| `8A`, `9A` | Self-test jobs `09`, `0A`, `0B`, `13` (off) | Output stages |
| `C2` | Self-test job `16` | Crash memory full, or a record with error bits |
| `C3` | Start | Settings: two copies differ, or the checksum is wrong |
| `C4` | Main loop | EEPROM write error |
| `C8` | Self-test job `06` | Clock and timer test |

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

The class table of the firmware is at `F658`. Code `C8` is not in it (its lamp is TBC). The module sends every code from `64` up to the tester as fault location `01` (`C23B`-`C247`), which is why BMW's text is the same for all of them.

The classes come from the real routine (`CA70`), run in an emulator (a PC program that runs the firmware instruction by instruction) for every code. [Fault entry](03-settings-memory.md#fault-entry) gives the bytes of a stored fault.

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Settings and memory](03-settings-memory.md) | [Contents](../README.md#the-documentation) | Next: [Program](05-program.md)
