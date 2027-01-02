# Airbag diagnosis

The airbag module of the BMW Z3 answers a diagnosis tool (tester) on the K-line (the single diagnosis wire). This page covers its commands, its status bytes and its fault codes. The manual of the module is [Airbag module](01-overview.md).

> [!CAUTION]
> The module fires airbags and belt tensioners.
> - Never send a write command (`07`, `09`, `0F`, `81`) to a module.
> - The module has an **undocumented factory/programming mode** on the diagnosis line. It needs no login and no unlock. One diagnosis command stops crash monitoring, so the module will not fire the airbags in a crash; the full mode can rewrite protected memory and run code on the module. **Do not try to enter it, and do not send a module unknown commands or raw text**, above all one fitted in a car. The exact commands are left out of this copy on purpose.
> - **There are two command channels on the one wire.** Besides the normal DS2 **hex** commands on this page, the module also reads **plain ASCII text** — a completely different command set that belongs to the mode above. The two could hardly be more different, so stray text, a tool left in a terminal mode, or bytes meant for another unit can trip the text channel by accident, with no normal reply to warn you. See [Two command channels on one wire](#two-command-channels-on-one-wire).

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

On this page: [In short](#in-short) | [The line](#the-line) | [Two command channels on one wire](#two-command-channels-on-one-wire) | [A worked example](#a-worked-example) | [Commands](#commands) | [Frame layouts](#frame-layouts) | [Decoding the answers](#decoding-the-answers) | [Reading the memory](#reading-the-memory) | [Compared with INPA](#compared-with-inpa) | [Status bytes](#status-bytes) | [Fault codes](#fault-codes) | [Troubleshooting](#troubleshooting)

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

## Two command channels on one wire

Everything else on this page is **DS2**: binary frames made of an address byte, a length, a hex command number, data, and an XOR check (see [In short](#in-short)). The one K-line also carries a **second, completely separate channel: plain ASCII text**. It belongs to the undocumented factory/programming mode in the caution at the top of the page, and it needs no login and no unlock.

The two could hardly be more different — hex frames addressed to the module versus typed text — and that is the trap. A tool left in a terminal or text mode, a stray line of characters, or bytes meant for another unit on the shared wire can be read as text commands instead of DS2. You get no normal DS2 reply, and you cannot tell from the outside what the module did with them.

So keep the rule narrow: send a module only the DS2 read commands listed below, and **never raw text, typed characters, or unknown bytes** — above all a module fitted in a car. The text words, and the one hex command that reaches the mode, are left out of this documentation on purpose.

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
| `04` | `A4 05 04 ii` + check | `ii` = `00`: `A4 05 A0 cc` + check. `ii` = 1 to `cc`: `A4 0E A0` + 10 bytes + check | `cc` = number of stored faults. `ii` above `cc` gives status `B0` with `cc` |
| `06` | `A4 07 06 hh ll nn` + check | `A4` len `A0` + `nn` bytes + check, len = `nn` + 4 | `hh ll` = address, high byte first. `nn` = 1 to `10` (16). More gives `B0`. Needs login |
| `08` | `A4 05 08 bb` + check | `A4` len `A0 bb` + block + check, len = block length + 5 | `bb` = block `01` to `0D`. Other values give `B0`. Block lengths are in the table below |
| `0B` | `A4 04 0B AB` | `A4 14 A0` + 16 bytes + check | See Status bytes |
| `0E` | `A4 04 0E AE` | `A4 07 A0` + 3 bytes + check | The lock, EEPROM `0DE2`-`0DE4` |
| `80` | `A4 05 80 rr` + check | `A4 15 A0 rr` + 16 bytes + check | `rr` = record `01` to `03`. Other values give `B0`. Needs login |
| `90` | `A4 06 90 FF FF 32` | `A4 04 A0 00` | Any other two bytes give `B0` |
| `9E` | `A4 04 9E 3E` | `A4 04 A0 00` | Keeps the session, keeps the login |
| `9F` | `A4 04 9F 3F` | `A4 04 A0 00` | Ends the session and the login |

Logged on this car: `00`, `04` with index `00`, `06`, `08` with every block, `0E` and `90`. The rows `0B`, `80`, `9E`, `9F` and `04` with an index above 0 are built from the code and were run in an emulator, not sent to the car. [Decoding the answers](#decoding-the-answers) takes each answer apart.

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

## Decoding the answers

This section takes each answer apart, byte by byte, with a worked example. Data bytes are counted from 0, after the status byte. An example marked "logged" was read on this car. An example marked "emulator" comes from the real firmware run in an emulator with a fault put into its memory. An example marked "made up" is built by hand from the layout.

### Step 1 for every answer

1. Byte 1 is the address `A4`. Byte 2 is the length of the whole frame.
2. XOR all bytes of the frame. The result must be `00`.
3. Byte 3 is the status. Use the data only when it is `A0`. The one exception is fault read with status `B0`, where the data byte is the true fault count.
4. The data bytes lie between the status and the check byte: length minus 4 bytes.

Example, logged: `A4 07 A0 00 00 00 03`. Length `07` = 7 bytes. `A4` XOR `07` XOR `A0` XOR `03` = `00`, so the frame is intact. Status `A0`. Data: 7 - 4 = 3 bytes, `00 00 00`.

### Identity, command `00`

12 data bytes, EEPROM `0FDD`-`0FE8`. The digits are packed two per byte (BCD). BMW's result names are in the last column.

| Byte | Content | This car | EDIABAS result |
|---|---|---|---|
| 0 to 3 | Part number, 7 digits. The first digit of byte 0 is not part of it | `88 37 47 98` = 8374798 | `ID_BMW_NR` |
| 4 | Hardware number | `02` | `ID_HW_NR` |
| 5 | Coding index | `05` | `ID_COD_INDEX` |
| 6 | Diagnosis index | `05` | `ID_DIAG_INDEX` |
| 7 | Bus index | `00` | `ID_BUS_INDEX` |
| 8, 9 | Week and year of manufacture | `48 97` = week 48 of 1997 | `ID_DATUM_KW`, `ID_DATUM_JAHR` |
| 10 | Supplier number | `24` = Temic | `ID_LIEF_NR` |
| 11 | Software number | `38` | `ID_SW_NR` |

Logged: `A4 10 A0 88 37 47 98 02 05 05 00 48 97 24 38 B5`. It was read 11 times and was the same each time. The byte range is certain. That the fields lie in this order is likely: it is the order of BMW's results, and each value fits.

### Fault count, command `04` with index `00`

One data byte: the number of stored faults, 0 to 10.

Logged: `A4 05 A0 00 01`. Status `A0`, count `00`: the fault memory of this car is empty.

### One fault, command `04` with index 1 to 10

10 data bytes. Index 1 is the first slot of the fault memory, index 2 the next. A new fault takes the first free slot, so the order is the order of first storing. There are no gaps.

| Byte | Content | EDIABAS result, matched by meaning (likely) |
|---|---|---|
| 0 | Number of stored faults | `F_ANZ` |
| 1 | Location group. `01` for every internal code from `64` up | `F_ORT_NR` |
| 2 | Fault type, one bit per type, plus two flags: `02` = the fault is detected now, `80` = the fault has come back at least once | `F_ART1_NR` to `F_ART8_NR` |
| 3 | Repeat count. 0 = it happened once. It stops at `FF` | `F_HFK`, `F_SPORADIK` |
| 4 to 6 | Age of the first occurrence in seconds, high byte first | `BFU` |
| 7 to 9 | Seconds since the fault went away, high byte first. `00 00 00` while the fault entry is still open | `EFU` |

**Decode a fault in five steps.**

1. Take the `02` and `80` flags out of byte 2. What is left is the type mask.
2. Look up group and mask in [Fault location pairs](#fault-location-pairs). Each pair belongs to one internal code.
3. Flag `02` set: a test reports the fault in this moment. Flag `02` clear: no test reports it now.
4. Bytes 7 to 9 not zero: the entry is closed, and the value says how long ago.
5. Group `01` with mask `00`: it is an internal fault, and the answer does not say which. Read the slot with command `06` at address `0DE6` + 8 x (index - 1). Its first byte is the internal code: see [Fault entry](03-settings-memory.md#fault-entry) and [Internal faults](#internal-faults).

**Example 1, emulator: a fault that is present.** Request `A4 05 04 01 A4`. Answer `A4 0E A0 01 04 42 00 00 00 64 00 00 00 29`.

| Bytes | Value | Reading |
|---|---|---|
| 0 | `01` | One fault is stored |
| 1 | `04` | Group `04`: circuit 0, the driver airbag |
| 2 | `42` | `40` + `02`. Type `40` = resistance high. `02` = detected now |
| 3 | `00` | It has not come back |
| 4 to 6 | `00 00 64` | First seen 100 s ago |
| 7 to 9 | `00 00 00` | Still open |

Group `04` with mask `40` is internal code `15`: driver airbag, resistance high.

**Example 2, emulator: the same fault after it went away.** Answer `A4 0E A0 01 04 C0 02 00 01 2C 00 00 28 C8`.

| Bytes | Value | Reading |
|---|---|---|
| 2 | `C0` | `40` + `80`. Type `40` = resistance high. `80` = it has come back. `02` is clear: not detected now |
| 3 | `02` | It came back twice |
| 4 to 6 | `00 01 2C` | First seen 300 s ago |
| 7 to 9 | `00 00 28` | Gone for 40 s |

**What to know about the times and flags.**

- The times are ages, not clock times. They count seconds with the ignition on. The module has no calendar.
- An age runs over after 2^24 s, which is 194 days of ignition-on time.
- Flag `02` clears within 0.5 s after the fault stops. The entry closes later, when the fault counter has run down: 13 s in the emulator for code `15`. So `02` clear with `00 00 00` in bytes 7 to 9 is normal for a few seconds.
- A fault is stored 2.5 to 3 s after it appears. Codes `01` to `03` take about 20 s.
- With 10 faults stored, an 11th is not stored and nothing is overwritten.
- After power-up the count reads 0 until the first pass of the fault manager.

### Fault location pairs

Group and mask of the `04` answer for each internal code, and the place of the same fault in the `0B` status answer. Groups and masks are hexadecimal. The status byte number is decimal. The table is read from the firmware (`F543`, `F4DF`) and was checked in the emulator for every code.

Igniter circuits: the group is `04` + circuit, the status byte is the circuit.

| Circuit | Group | Status byte | Short to ground | Short to battery | Resistance low | Resistance high | Fitted, not coded |
|---|---|---|---|---|---|---|---|
| 0 Driver airbag | `04` | 0 | `04` | `05` | `14` | `15` | `24` |
| 1 Driver tensioner | `05` | 1 | `06` | `07` | `16` | `17` | `25` |
| 2 Passenger tensioner | `06` | 2 | `08` | `09` | `18` | `19` | `26` |
| 3 Passenger airbag | `07` | 3 | `0A` | `0B` | `1A` | `1B` | `27` |
| 4 Left side airbag | `08` | 4 | `0C` | `0D` | `1C` | `1D` | `28` |
| 5 Right side airbag | `09` | 5 | `0E` | `0F` | `1E` | `1F` | `29` |
| 6 Left head airbag | `0A` | 6 | `10` | `11` | `20` | `21` | `2A` |
| 7 Right head airbag | `0B` | 7 | `12` | `13` | `22` | `23` | `2B` |
| Mask in the `04` answer | | | `08` | `10` | `20` | `40` | `00` |
| Mask in the `0B` answer | | | `10` | `08` | `20` | `40` | `80` |

**The masks `08` and `10` are swapped between the two answers.** In the `04` answer `08` is ground and `10` is battery. In the `0B` answer `08` is battery and `10` is ground.

Other codes:

| Code | `04` group, mask | `0B` byte, mask | Code | `04` group, mask | `0B` byte, mask |
|---|---|---|---|---|---|
| `01` | `02`, `04` | 14, `10` | `3D` | `18`, `08` | 12, `08` |
| `02` | `02`, `10` | 14, `08` | `3E` | `18`, `10` | 12, `10` |
| `03` | `03`, `20` | 14, `20` | `3F` | `19`, `01` | 12, `20` |
| `2C` | `10`, `08` | 10, `04` | `40` | `19`, `04` | 12, `40` |
| `2D` | `10`, `01` | 10, `02` | `41` | `1A`, `00` | 12, `80` |
| `2E` | `10`, `10` | 10, `01` | `42` | `1F`, `00` | 13, `01` |
| `2F` | `11`, `08` | 10, `40` | `43` | `1B`, `00` | 13, `04` |
| `30` | `11`, `01` | 10, `20` | `44` | `1B`, `08` | 13, `08` |
| `31` | `11`, `10` | 10, `10` | `45` | `1B`, `10` | 13, `10` |
| `32` | `10`, `00` | 10, `08` | `46` | `1C`, `08` | 14, `01` |
| `33` | `11`, `00` | 10, `80` | `47` | `1C`, `01` | 14, `02` |
| `34` | `12`, `00` | 11, `01` | `48` | `1C`, `10` | 14, `04` |
| `35` | `13`, `00` | 11, `02` | `49` | `1D`, `00` | 13, `20` |
| `37` | `15`, `00` | 11, `08` | `55` | `20`, `00` | 11, `40` |
| `38` | `16`, `00` | 11, `10` | `56` | `14`, `00` | 11, `04` |
| `3A` | `18`, `20` | 12, `01` | `57` | `21`, `00` | 11, `80` |
| `3B` | `18`, `40` | 12, `02` | `58` | `17`, `00` | 11, `20` |
| `3C` | `18`, `00` | 12, `04` | `64` and up | `01`, `00` | Never shown |

[Other faults](#other-faults) gives the meaning of each code. The codes `36`, `39`, `4A` to `54` and `59` to `63` are not used.

### Status, command `0B`

16 data bytes. Bytes 0 to 14 hold one bit per fault location: 1 = good, 0 = a test reports this fault now. Byte 15 is the live state with the other sense: 1 = yes. [Status bytes](#status-bytes) names every bit.

**The status is not the fault memory.**

- A bit goes to 0 in the first pass in which a test fails, before the fault is stored. It goes back to 1 within 0.5 s after the fault stops, also when the fault stays stored.
- So the status can show a fault while the fault count is 0, and a stored fault can be missing in the status.
- Internal faults (`64` and up) never show in the status.

**Example 1, emulator: no fault.** Request `A4 04 0B AB`. Answer `A4 14 A0 FF FF FF FF FF FF FF FF FF FF FF FF FF FF FF 3C D3`.

| Bytes | Value | Reading |
|---|---|---|
| 0 to 14 | `FF` | Every bit is 1: no test reports a fault |
| 15 | `3C` | Bits `01`, `02`, `40` and `80` are 0: no belt buckled, passenger seat empty, no child seat. The bits `04` to `20` are not used and always read 1 |

**Example 2, emulator: driver airbag, resistance high, present.** Answer `A4 14 A0 BF FF FF FF FF FF FF FF FF FF FF FF FF FF FF 3C 93`.

| Bytes | Value | Reading |
|---|---|---|
| 0 | `BF` | Circuit 0, the driver airbag. `BF` is `FF` without bit `40`: resistance high |
| 1 to 14 | `FF` | No other fault |

**Reading byte 15 on this car.** No buckle switch and no child seat detection are coded, so the bits `01`, `02` and `80` stay 0. The seat mat is coded, so bit `40` follows the mat. A fault-free answer therefore ends in `3C` with an empty passenger seat and in `7C` with a person on it, or with a mat signal that cannot be read. These two values follow from the coding. No status answer was logged on this car.

Bits that no fault uses always read 1: the bits `01`, `02`, `04` of bytes 0 to 7, all of bytes 8 and 9, the bits `02`, `40`, `80` of byte 13 and the bits `40`, `80` of byte 14.

### Coding blocks, command `08`

Data byte 0 repeats the block number. The block follows. A block number outside `01` to `0D` gives status `B0`. Logged: the request for block `00` gave `A4 05 B0 00 11`.

**Block 1, the equipment flags.** 6 bytes: the three flag bytes, and then their second copy. Logged: `A4 0B A0 01 8F 01 F2 8F 01 F2 0E`.

| Byte | Value | Bit by bit |
|---|---|---|
| 0 | `8F` = 1000 1111 | `01` driver airbag: fitted. `02` driver tensioner: fitted. `04` passenger tensioner: fitted. `08` passenger airbag: fitted. `10` driver buckle switch: no. `20` passenger buckle switch: no. `40` pressure sensor: no. `80` no name: 1 |
| 1 | `01` = 0000 0001 | `01` seat occupancy detection: yes. `02` firing rule: 0 = `ece`, 1 = `us`. `04` to `20` side airbags: no. `40` trigger switch: no. `80` child seat detection: no |
| 2 | `F2` = 1111 0010 | `02` seat mat type digital: 1. The other bits: 0, and `F0` without a name. The firmware reads none of byte 2 |
| 3 to 5 | `8F 01 F2` | The second copy. It must equal the first. When the copies differ, the module uses built-in flags and stores fault `C3` |

[Equipment flags](03-settings-memory.md#equipment-flags) says what each bit changes in the firmware.

**Block 2, the manufacturer data.** 10 bytes. Logged: `A4 0F A0 02 04 15 01 98 00 10 00 00 00 00 91`.

| Byte | Value | Reading | Level |
|---|---|---|---|
| 0 | `04` | Series. BMW's values: `01` E34, `03` E31, `04` E36, `05` E38, `06` E39, `07` E46, `08` E53 | Certain, from BMW's coding data |
| 1 to 3 | `15 01 98` | Coding date, day, month, year in BCD: 15.01.98 | Likely |
| 4 to 9 | `00 10 00 00 00 00` | Not decoded. BMW's job also returns a plant code and a dealer code from this block. Which bytes hold them is not known | Not known |

The firmware uses none of these bytes. It stores them and hands them out.

**Blocks 3 to 7 and 8 to 12, the crash parameter set.** 16 bytes per block. Blocks 3 to 7 are copy 1, offsets 0-15, 16-31, 32-47, 48-63 and 64-79. Blocks 8 to 12 are copy 2 in the same order. Logged, block 3: `A4 15 A0 03 8C 01 13 0D 0A 28 FF FE 0A 18 EE E4 06 0A 0F 64 DD`.

1. Read blocks 3 to 7 and put the 80 bytes in a row.
2. Add bytes 0 to 77 as a 16-bit sum. It must equal bytes 78 and 79, high byte first. This car: `18 A6`.
3. Read blocks 8 to 12 and compare them with copy 1, byte for byte.
4. Look up each byte in [Every crash setting](02-crash-detection.md#every-crash-setting). [How the stored bytes unpack](02-crash-detection.md#how-the-stored-bytes-unpack) turns a stored byte into its value.

In the logged block 3, bytes 0 to 2 (`8C 01 13`) are the label of the set, byte 3 (`0D` = 13) is the window length in ms and byte 4 (`0A` = 10) is time T1.

**Block 13, the chassis number.** 10 bytes: the last 7 characters of the chassis number in 5 bytes, then 5 bytes `00`. The two letters are stored as text and the five digits are packed two per byte. The firmware does not use it.

### Lock, command `0E`

3 data bytes, EEPROM `0DE2`-`0DE4`. Logged: `A4 07 A0 00 00 00 03`.

| Value | Reading |
|---|---|
| `FF FF FF` | Not locked. The module lights the lamp, and the crash records can still be erased |
| Anything else | Locked. This car: `00 00 00` |

BMW's data calls the three bytes a test stamp and says that they can hold any value. INPA shows only "set" or "not set". The firmware tests only if all three are `FF`.

### Crash record, command `80`

Data byte 0 repeats the record number, 1 to 3. The 16 bytes of the record follow. An empty record reads 16 x `FF`, with status `A0`: `A4 15 A0 01` + 16 x `FF` + `10`. All three records of this car are empty.

**Example, made up**, in the layout of [Crash record](03-settings-memory.md#crash-record): `3C 0D BB A0 0C 14 19 00 00 00 05 06 06 20 AA 01`.

| Byte | Value | Reading |
|---|---|---|
| 0 | `3C` | Fire plan: `04` driver tensioner and `08` passenger tensioner at level 1, `10` driver airbag and `20` passenger airbag at level 3 |
| 1 to 3 | `0D BB A0` | Operating time in steps of 2 s: 900,000 x 2 s = 500 hours |
| 4 | `0C` | Level 1 was reached 12 ms after the fire routine started |
| 5 | `14` | Level 2 after 20 ms |
| 6 | `19` | Level 3 after 25 ms |
| 7 | `00` | Not `AA`: no rear impact |
| 8, 9 | `00 00` | Not `AA`: no side airbag, left and right |
| 10 | `05` | Input `1006.6` became active after 5 ms |
| 11, 12 | `06 06` | Current flowed for 6 ms in the driver airbag and in the passenger airbag |
| 13 | `20` | Flags: passenger seat occupied. No error bit (bits 0 to 3) |
| 14 | `AA` | The record is complete |
| 15 | `01` | Second end mark |

- The times hold only the low byte, so a time above 255 ms starts again at 0.
- Compare bytes 1 to 3 with the operating counter to see how long ago the crash was.
- A record with an error bit in byte 13, or three records, stores fault `C2`.

### Memory, command `06`

The data bytes are the memory content from the address upward, lowest address first. The length byte is the count + 4. A count of 0 gives `A4 04 A0 00`. A count above `10` gives status `B0`.

Logged: `A4 07 06 FF F0 10 BA` read 16 bytes at `FFF0`. The data ended `A8 80 A8 83 A8 86 A8 89 A8 8C A8 8F A0 02 A0 02`. These are eight vectors of two bytes, high byte first: the last two, `A0 02`, are the clock monitor and the reset vector. [Reading the memory](#reading-the-memory) gives the ranges, and the EEPROM map on the Settings and memory page decodes a dump of the EEPROM.

### Login `90`, keep-alive `9E`, end `9F`, fault clear `05`, and the write commands

No data. A good answer is `A4 04 A0 00`. The write commands `07`, `09`, `0F` and `81` also answer with the status alone.

### Answers with another status

| Status | Meaning | What to do |
|---|---|---|
| `A1` | Busy. The EEPROM writer did not pause in time (about 440 ms), or another request was still open | Send the same request again |
| `A2` | Refused: no login, or the lock is set | Log in with `90`. A refusal by the lock cannot be lifted |
| `B0` | Wrong parameter: index, block number, record number or count | Correct the request |
| `B1` | A write or its check failed | - |
| `FF` | Unknown command. The answer is `A4 04 FF 5F` | - |

**Do not decode the data behind such a status.** Several commands send the length of a good answer with bytes that are left from an earlier answer. Example from the emulator: a crash record read with record number 4, sent after an identity read, answered `A4 15 B0 04 37 47 98 02 05 05 00 48` and so on: status `B0`, and behind it bytes of the part number. The one exception is the fault read: with `B0` its data byte is the true fault count.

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

## Status bytes

Command `0B` (`STATUS_LESEN`) returns 16 data bytes in a frame of 20 bytes (length byte `14`). In bytes 0 to 14 a bit of 1 means good, and a bit of 0 means that a test reports the fault now. The status does not show the fault memory. Byte 15 is the live state. The names come from `ZAE2.PRG`, and the firmware agrees with them.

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
| 15 | Live state, 1 = yes | `01` driver belt buckled (RAM `DF.0`), `02` passenger belt buckled (`DF.2`), `40` passenger seat occupied (`CF.0`), `80` child seat (`CF.1`) |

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
