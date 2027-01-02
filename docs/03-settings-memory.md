# Airbag settings and memory

The airbag module of the BMW Z3 keeps its crash parameter set (the values that tune the crash calculation), its coding (equipment flags), its self-test job mask, its calibration and its records in 640 bytes of EEPROM (memory that keeps its content without power). This page covers what each byte means and what each setting changes. The manual of the module is [Airbag module](01-overview.md).

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

On this page: [In short](#in-short) | [Loading and checks](#loading-and-checks) | [Equipment flags](#equipment-flags) | [Which level fires which circuit](#which-level-fires-which-circuit) | [Seat mat signal](#seat-mat-signal) | [Belt buckle switches](#belt-buckle-switches) | [Job mask](#job-mask) | [Calibration](#calibration) | [EEPROM map](#eeprom-map) | [Troubleshooting](#troubleshooting)

## In short

| Block | Holds | Value in this car | Detail |
|---|---|---|---|
| Coding (equipment flags) | Which parts the car has, `ece` or `us` | `8F 01 F2` | [Equipment flags](#equipment-flags) |
| Crash parameter set | The thresholds (values that decide on firing) of the crash calculation | BMW set `e36_7` | [Crash detection](02-crash-detection.md#crash-settings) |
| Calibration | Limits and gains of this one unit | See the table | [Calibration](#calibration) |
| Self-test job mask | Which self-tests run | `C7 FF F5 00` | [Job mask](#job-mask) |
| Records | Crash records, faults, operating time | No crash, 3462 hours | [EEPROM map](#eeprom-map) |

The crash parameter set of this car is exactly BMW's own set `e36_7` from `ZAE2.C05`, in both copies. BMW's coding data gives each crash set a name. `e36_7` reads as E36/7, BMW's code for the Z3 roadster (likely). The meaning of the other names, such as `e36_15ms` and `140_04`, is not known.

## Loading and checks

At a cold start the firmware (the program in the module) copies four blocks from EEPROM to RAM (`E4C1`, `E4CC`, `D600`, block table `D620`). It then checks the crash set and unpacks it (`A186`, `AD2C`).

| Block | Copy 1 | Copy 2 | Bytes | ROM default | RAM | Code |
|---|---|---|---|---|---|---|
| 3 self-test job mask | 0E60 | 0E64 | 4 | F6AC `C7 FF F5 00` | 00D6 | D67F |
| 2 equipment flags | 0E51 | 0E54 | 3 | F6A9 `0F 00 00` | 00D3 | D664 |
| 1 calibration | 0F0B | 0F2B | 31 (not 32) | F6B0 | 0153 | D649 |
| 0 crash parameters | 0E6A | 0EBA | 80 | F6D0 | 005C (raw) | D62E |

| Situation | What happens | Proof | Level |
|---|---|---|---|
| Both copies equal | copy 1 is copied to RAM | D6DE-D728 | certain |
| One byte differs | No copy wins. The code does not look for the good one. The **whole** block comes from ROM; only that block | D70B-D713 | certain |
| Then | fault C3 is raised; listed class 1 = stored, SRS warning lamp on. Start value 79+16 passes the storage limit 80 at once | E4CF-E4D5, list F632, CBDC-CBE3, CCF8, CB7A-CB85, C9AC-C9B8 | certain for the fault path; lamp certain by C9B8 -> CFEF -> D012 -> D02B |
| Then firing | stays armed with the ROM values (the ROM crash set has a valid checksum) | no A369 call on this path | certain |
| Crash block never coded: checksum words (0EB8 and 0F08) both FFFF, or both 0000 | ROM set to RAM, result bad (C3), and A369 sets 012F = 72h: the crash result is ignored at A461/A4D2, so **no firing** | D69D-D6D9 | certain |
| Crash set in RAM fails the sum test | A369 (no firing) + fault C3 | AD38-AD54, A1A0-A1A9 | certain |
| Two equal but wrong copies of flags, calibration or self-test job mask | not detected, they have no checksum | D69B skips, AD2C covers only 005C-00AB | certain |
| Repair | no routine writes a good copy over a bad one | all callers of the EEPROM writer EFBB checked | certain |

ROM default flags mean: 4 circuits fitted, no seat occupancy mat (SBE) (passenger always counts as present), ECE, no buckle switches.

The checksum is the 16-bit sum of bytes 0 to 77 of the crash set, stored in bytes 78 and 79. This car: `18A6`, correct. The rule is correct for all 33 sets checked: this car, the built-in set and BMW's files. The unpacking rules give 102 RAM values, and all 102 equal the RAM dump (a copy of the memory, read out of the module) of this car.

## Equipment flags

This car has `8F 01 F2`, and both copies are equal. The firmware swaps the two middle groups when it loads the flags (`D731`-`D74D`). So a bit in RAM is not at its place in the EEPROM.

| RAM byte | Holds |
|---|---|
| `00D3` | Circuits in bits 0-3, side airbags in bits 4-7 |
| `00D4` | Bits 0, 1, 6, 7 of byte 1. Bits 4-7 of byte 0 are in its bits 2-5 |

The rule gives `0F 21 F2` for this car, which equals the RAM dump.

### Flag byte 0

| Mask | BMW name | Car | RAM | 0 | 1 | Proof | Level |
|---|---|---|---|---|---|---|---|
| 01 | AIRBAG_FAHRER | 1 | D3.0 | circuit 0 gets only the "fitted but not coded" test (self-test job `0`, fault 24) | circuit 0 tested at start-up (boot) and while driving | E507 E576 E77F | certain |
| 02 | GURTSTRAFFER_FAHRER | 1 | D3.1 | same, fault 25 | circuit 1 tested | same | certain |
| 04 | GURTSTRAFFER_BEIFAHRER | 1 | D3.2 | same, fault 26 | circuit 2 tested | same | certain |
| 08 | AIRBAG_BEIFAHRER | 1 | D3.3 | same, fault 27 | circuit 3 tested | same | certain |
| 10 | GURTSCHLOSS_FAHRER | 0 | D4.2 | an input that looks like a real buckle switch gives fault 32 (DB54). Driver belt tensioner (pretensioner) always allowed (EEEB); driver bag level from ECE/US | faults 2C/2D/2E; buckled = high level, open = low level; open buckle removes the tensioner | DB50-DB9F EEB8-EEEB | certain (that 288-512 means buckled is likely) |
| 20 | GURTSCHLOSS_BEIFAHRER | 0 | D4.3 | same, fault 33 | faults 2F/30/31; buckled: tensioner + bag at high level, without asking the occupancy bit; open and occupied: us = bag at low level without tensioner, ece = tensioner + bag at high level; open and empty: nothing | DB62-DBC7 EEEE-EF47 | certain |
| 40 | DRUCKSENSOR | 0 | D4.4 | - | - | **no code reads it** | certain |
| 80 | (no name) | 1 | D4.5 | - | - | **no code reads it** | certain |

The fitted bits control **monitoring only**. The firing code `E886`-`EB50` never reads `00D3`: an uncoded circuit still gets its fire command (output bits `B3`/`B4` at `E95B`, `E988`, `E9E3`, `E9F3`). Certain.

### Flag byte 1

| Mask | BMW name | Car | RAM | 0 | 1 | Proof | Level |
|---|---|---|---|---|---|---|---|
| 01 | ERKENNUNG_SITZBELEGUNG | 1 | D4.0 | CF.0 is always 1 = passenger present, always fires. A mat signal that is seen gives fault 41 | the mat decides CF.0. Empty seat: no passenger bag and no passenger tensioner. Mat faults 3A-3E. Any faulty or missing signal counts as occupied | D460-D470 D4A7-D4D8 EF49-EF80 | certain |
| 02 | AUSLOESEKRITERIUM | 0 = ece | D4.1 | ece: bags at the high level | us: bags at the low level (earlier). Used for driver without buckle switch, and for the passenger without (or with unclear) buckle signal | EECE-EED7 EF2A EF40 EF61 | certain |
| 04 08 10 20 | SIDEBAG_LINKS, _RECHTS, _FOND_LINKS, _FOND_RECHTS | 0 | D3.4-D3.7 | - | - | **no code reads them**: all circuit loops stop at circuit 3 (E4FB, E56A, E773) | certain |
| 40 | TRIGGERSCHALTER | 0 | D4.6 | - | - | **no code reads it** | certain |
| 80 | KINDER_SBE | 0 | D4.7 | child-seat bits CF.1, CF.2 held at 0 = bag allowed. A child-seat signal that is seen gives fault 49 | CF.1 = 1 unless the mat says "no child seat"; CF.2 = child-seat part faulty. Either one: passenger bag off, tensioner stays for an occupied seat (and also for an empty mat when a child seat is seen, EF7B-EF82). Faults 42-45 | D473-D494 D4DC-D502 EF1C-EF82 | certain |

### Flag byte 2

| Mask | BMW name | Car | Result | Level |
|---|---|---|---|---|
| 01, 02, 04, 08, F0 | KSE_A/D, SBE_A/D, GURTSCHLOSS_A/D, ABLAUFSTEUERUNG, (no name) | 0, 1, 0, 0, F | **no code reads RAM 00D5 at all.** The seat mat is always decoded as digital (D2A3), the buckle inputs are always measured as analog (DAA8) | certain |

The side-bag firing code exists (`ECA5`-`ECD0`, output chip bits `B7`/`B8`) but nothing ever sets its start flags `A7.4` and `A7.5`: dead code in this version. Certain for direct and extended addressing; no indexed write to `00A7` was found.

## Which level fires which circuit

`00E1` is filled by `EEB5` when a crash starts; `ECD4` moves its bits to the fire request `0238`. The conditions below compare the delta-v integral (a running sum of acceleration) with the thresholds.

| Level (in the code) | Condition | Circuits for this coding (ece, no buckles, mat) |
|---|---|---|
| 1 = A7.2 | integral + offset 16 > threshold | driver tensioner; passenger tensioner if occupied |
| 2 = A7.0 | integral > threshold | none with ece (driver and passenger bag with us) |
| 3 = A7.1 | integral > high threshold (offset 28/29/30) | driver bag; passenger bag if occupied |
| A7.7 | integral >= 125, fixed in code (BCC1) | start of fire routine E79F, no output yet |

The pulse times are fixed in the code and are not settings (certain).

| Output | Starts | Ends | Code |
|---|---|---|---|
| Airbag | At its level | After 6 ticks with input `1006.6` active | `EA49`-`EA90` |
| Belt tensioner | At its level, and only while `1006.6` is active | 6 ms after its start | `E9C7`, `EA9B`-`EAB5` |
| All | - | 50 ms after the last start | `EAE8`-`EB10` |

`1006.6` is likely the mechanical safing sensor. The code records when it closes (`EE27`). There is no delay setting per circuit.

## Seat mat signal

One input (`00B5.0`) is sampled every 10 ms. Ten samples make one bit: 7 or more high = 1, 0-3 = 0, 4-6 = invalid. One frame is 8 bits.

| Frame | Occupied | Child-seat part | Internal flags D0 |
|---|---|---|---|
| 01 | no | no child seat | 40 |
| 0D / 31 / 3D | yes | no child seat | 41 / 42 / 40 |
| 13 | no | faulty | A0 |
| 07 | no | child seat | 80 |
| 2F / 1F / 23 | yes | faulty | A0 / A1 / A2 |
| 0B / 37 / 3B | yes | child seat | 81 / 82 / 80 |
| no start after 3 s | yes | child seat (bag off if KINDER_SBE = 1) | 10 |
| all low / anything else | yes | same | 08 / 04 |

- **Mat faults:** with the mat coded, `D0.0` to `D0.4` become faults `3A`, `3B`, `3C`, `3D`, `3E`.
- **Child seat faults:** with the child seat coded, `D0.5`, `D0.2`, `D0.3`, `D0.4` become `42`, `43`, `44`, `45`.
- **Before the first frame:** `CF` is `03` (`D28D`).
- **RAM dump of this car:** `CF` = `00` and `D0` = `00`, so the seat was empty and there was no fault.

## Belt buckle switches

This car has no buckle switches coded, and the firmware ignores the buckle state. The seat mat decides for the passenger, and the `ece` or `us` coding flag decides the airbag level. The firmware can use the switches when they are coded. The table comes from the real firing code (`EEB5`), run in an emulator (a PC program that runs the firmware instruction by instruction).

| Seat | Buckle | Tensioner | Airbag, `ece` | Airbag, `us` |
|---|---|---|---|---|
| Driver | Not coded (this car) | Level 1 | Level 3 | Level 2 |
| Driver | Buckled | Level 1 | Level 3 | Level 3 |
| Driver | Open | Does not fire | Level 2 | Level 2 |
| Driver | Switch faulty | Level 1 | Level 2 | Level 2 |
| Passenger, seat occupied | Not coded (this car) or faulty | Level 1 | Level 3 | Level 2 |
| Passenger | Buckled, also with an empty mat | Level 1 | Level 3 | Level 3 |
| Passenger, seat occupied | Open | `ece`: level 1. `us`: does not fire | Level 3 | Level 2 |
| Passenger, seat empty | Not coded, open or faulty | Does not fire | Does not fire | Does not fire |

- **Without coding** the buckle bits are forced to "not buckled" (`DB9C`, `DBC7`), so `STATUS_LESEN` always shows an open belt.
- **The test still runs.** When the module measures a real switch that is not coded, it stores fault `32` (driver) or `33` (passenger).
- **The wiring has a place for them.** The North American Z3 manual for model year 1998 shows switch S58 (driver) on connector X74 pin 12 and S59 (passenger) on pin 8 (PDF pages 124 to 126). The European manual of the same year shows no buckle switch (four-cylinder edition, PDF pages 142 to 146).

## Job mask

The mask switches each self-test job of table `F720` on or off. Bit n is in byte n/8 at place n mod 8. The firmware reads it at `D586`, called from `E5F2`, `E65D` and `D99E` (certain).

- **Off on this car:** self-test jobs `03`, `04`, `05`, `11`, `13`, `18`, `19`.
- **No effect:** the bits of self-test jobs `05` and `06`, because the firmware calls these two directly.
- **Empty routines:** self-test jobs `18` and `19`.
- **Origin:** `0E60` is not in BMW's coding file. It equals the ROM default.

| Self-test job | Routine | First fault | Test (likely where marked) |
|---|---|---|---|
| 00 | DBCB | 24 + circuit | igniter (squib) found but not coded |
| 01 | E245 | 14 + 2 x circuit | igniter resistance low / high, limits from calibration |
| 02, 15 | DD64, DD75 | 01 | lamp feedback (likely) |
| 03 off | DA0C | 80 | charge-up ratio test, limit 0171 (likely reserve capacitor) |
| 04 off | E166 | 68, 69 + 3 x circuit | discharges the measured line for 37 ms and expects 78 to 96 % to remain (likely a test of the firing capacitor of the circuit) |
| 07 | E20C | 6A + 3 x circuit | level of the same line below BF (likely the voltage of the firing capacitor). An open igniter likely does not raise it |
| 06 | E0A2 | C8 | clock and timer test, 2 s steps |
| 08 | DDA1 | 04 + 2 x circuit | igniter line level, limits from calibration (likely short to minus / plus) |
| 09, 0A, 0B, 13 off | DE10.. | 9A / 8A | output stage tests |
| 0C | E02F | 03 | analog level below 158 of 255, with hysteresis 175 (likely supply voltage) |
| 0D | DBF7 | 64, 65 / 66, 67 | accelerometer self-test, limits from calibration |
| 0E | DAA8 | 2C-33 | buckle inputs |
| 0F / 17 | D4A7 / D4DC | 3A-41 / 42-49 | seat mat / child seat |
| 11 off, 12 | DFC8, DFA7 | 88 | input 1006.6 (likely safing sensor) |
| 14 | DCA2 | 82, 83 | accelerometer zero point |
| 16 | DC99 | C2 | crash memory full (3 records) or a record with one of the flag bits 0 to 3 of its byte 13 (EE51-EEA5). A record with flags FF does not count |

## Calibration

Not in BMW's coding file, no checksum, no firmware routine writes it on its own. Likely set in the factory for each unit.

| EEPROM | RAM | Car | ROM | Use | Proof | Level |
|---|---|---|---|---|---|---|
| 0F0B-0F12 | 0153-015A | 47 BD, 35 B9, 35 BA, 38 C1 | 50 D8, 3F D8 x3 | circuits 0-3: lowest / highest ADC (analog-to-digital converter: it turns a voltage into a number) value for the igniter resistance | E277-E292, DBD9-DBEE | certain. Ohm value unknown |
| 0F13-0F1A | 015B-0162 | FF x8 | 3F D8 x4 | circuits 4-7, never tested here | circuit loops end at 3 | certain |
| 0F1B / 0F1C | 0163 / 0164 | 7B / 83 | 80 / 80 | gain of accelerometer 1 / 2 (128 = 1.0; here 0.96 / 1.02) | A193-A19B, AED8 | certain |
| 0F1D / 0F1E | 0165 / 0166 | 80 / 80 | 80 / 80 | zero point of accelerometer 1 / 2. Self-test job 14 allows +-(627 / gain) counts | A189-A191, DCDB-DD5D | certain |
| 0F1F-0F20 / 0F21-0F22 | 0167-016A | 4A 89 / 48 86 | 28 78 x2 | accelerometer self-test response, lowest / highest | DC64-DC84 | certain |
| 0F23-0F24 | 016B-016C | 52 D1 | 52 D6 | self-test job 08 level limits for circuits 0-3 | DDC2-DDC8 | certain |
| 0F25-0F26 | 016D-016E | FF FF | 52 D6 | same, circuits 4 and up, not used here | DDD6-DDDC | certain |
| 0F27-0F28 | 016F-0170 | FF FF | 52 D6 | no reader | xref | certain |
| 0F29 | 0171 | 9C | 9C | limit of self-test job 03, which is switched off | DA82 | certain |

## EEPROM map

Writer `EFBB`/`F0B8` works in the background, verifies each byte, and raises `C4` on a write error (`F21D`). The lock (BMW: Verriegelung) is `B0.6`: set at power-up when `0DE2`-`0DE4` are not all `FF` (`A32C`). After that the general write command refuses all addresses below `0DE6` (`C3A8`-`C3B9`). This car is locked.

| Range | Content on this car | Owner | What is stored, when | Level |
|---|---|---|---|---|
| 0D80-0DB1 | FF | none | no routine uses it; only the general read/write command reaches it | certain |
| 0DB2-0DC1 | FF | crash record 1: ED03, EDC4, E837; read C6B0; search EE51, CEDE | see below | certain |
| 0DC2-0DD1 | FF | crash record 2 | next crash | certain |
| 0DD2-0DE1 | FF | crash record 3 | then full: no more records, firing still works, fault C2 | certain |
| 0DE2-0DE4 | 00 00 00 | A32C; read C42D, write C45A | 3-byte stamp written once. It makes the lock. FF FF FF = "not finished", lamp on (A346) | certain; likely end-of-line stamp |
| 0DE5 | 03 | C877 | diagnosis runs only when this is 03 | certain |
| 0DE6-0E35 | FF | fault memory: CD83, CA5B, C909, C9 routines; clear C972 | 10 entries x 8 bytes | certain |
| 0E36-0E4F | 001F 003F 005F 007F 009F, 00BE 1026, 00.. | operating counter: CE8D, CF6F, CFB3 | 4-byte seconds counter at 0E36 + pointer. Saved at power-off and every 2^21 s (582 h), when the pointer moves 2 bytes on | certain |
| 0E50 | 0A | CE97, CFD5 | pointer, so the counter is at 0E40: 00BE1026h = 12 455 974 s = 3460 h. RAM: 12 462 536 s = 3462 h | certain |
| 0E51-0E56 | 8F 01 F2 x2 | D664 | equipment flags | certain |
| 0E57-0E5F | FF | none | free | certain |
| 0E60-0E67 | C7 FF F5 00 x2 | D67F | self-test job mask | certain |
| 0E68-0E69 | FF | none | free | certain |
| 0E6A-0EB9, 0EBA-0F09 | set e36_7 | D62E | crash parameters | certain |
| 0F0A | 03 | none | no reader found | unknown |
| 0F0B-0F29, 0F2B-0F49 | see [Calibration](#calibration) | D649 | calibration; 0F2A = FF free | certain |
| 0F4A-0F5E | FF, "xxxxxxxx", 00 00, "xxxxxxxx", 00 00 | none | two ASCII numbers, likely serial numbers of the two accelerometers | use certain (none), meaning likely |
| 0F5F-0FB6 | FF | none | free | certain |
| 0FB7 | DF | A657, A68C | stop reasons. A cleared bit stays cleared: new value = old AND 00B1 | certain |
| 0FB8-0FBE | FF | none | free | certain |
| 0FBF-0FC8 | "xxxxxxxxxx" | none | ASCII, likely a chip or lot number | likely |
| 0FC9-0FDC | FF | none | free | certain |
| 0FDD-0FE8 | 88 37 47 98 02 05 05 00 48 97 24 38 | C1CF | identity answer, 12 bytes: part number 8374798, later week 48 / year 97 and software 38 | certain (range); field names likely |
| 0FE9-0FF2 | 04 15 01 98 00 10 00 00 00 00 | table F60B, block 2 | coding block 2: series 04 = e36, date 15.01.98 | certain |
| 0FF3-0FFC | xx xx xx xx xx 00.. | table F60B, block 13 | coding block 13: chassis number | certain |
| 0FFD-0FFF | FF | none | free | certain |

Coding blocks 1-12 are reached through the table at `F60B` (address, length); read `C564`, write `C5E3`.

### Crash record

| Byte | Content | Written by |
|---|---|---|
| 0 | fire plan 00E1 (which level fires which circuit). Bits: 04 driver tensioner and 08 passenger tensioner at level 1, 01 driver bag and 02 passenger bag at level 2, 10 driver bag and 20 passenger bag at level 3. This car gives 3C with an occupied seat | ED12 |
| 1-3 | operating counter / 2 (2 s steps) | ED19-ED65 |
| 4 | ms from the start of the fire task to level 1 (tensioner). The task starts at the wake-up flag `A7.7` (integral 125). Stored value = flag time minus wake-up time, or 1 ms more | EB65 |
| 5 | ms to level 2. Stored also when no circuit fires at level 2 (ece coding) | EB7A |
| 6 | ms to level 3 (high) | EB8F |
| 7 | AA = rear impact seen | EBA4 |
| 8 / 9 | AA = side bag left / right (dead here) | EBB6 EBC8 |
| 10 | ms until input 1006.6 was active. 00 = active when the task started. FF = never active (the byte is preset to FF at E8AE) | EE32 |
| 11 / 12 | Pulse count of the driver bag / passenger bag: the ms in which the output was on and input 1006.6 was active (`00F6`, `00F7`). The output ends at 6, so 06 = full pulse. It is a count, not a measured current | EA49-EA5F EC89 EC90 |
| 13 | flags, where .0 to .3 are the error bits for fault C2: .0/.1 driver/passenger bag had under 2 ms; .2/.3 1006.6 open when that bag was started; .4 long supply dropout (likely); .5 passenger seat occupied (CF.0); .7 output chip read-back error | EC53-EC7E E970 E99D EBDC |
| 14 | AA = record complete | EC98 |
| 15 | 01 = second end mark | E832-E855 |

Bytes 0-3 are written at once when a level is reached, 4-14 at the end. Times hold only the low byte. A start without a level (A7.7 only) writes nothing. No acceleration curve is stored. Diagnosis can erase the records only before the lock is set (C70F, C725).

The firmware writes a record in three steps. A record that stops after a step shows when the supply was lost.

| Step | Bytes | When | A record that ends here means |
|---|---|---|---|
| 1 | 0-3 (`ED6A`) | 1 to 2 ms after the first level (front) or the rear-impact flag | Supply lost during the firing. No times are stored |
| 2 | 4-14 (`EDCB`) | When the fire task ends: 50 ms after the last output start and the wake-up flag gone. About 60 ms after step 1 for a front crash, about 200 ms for a rear impact | Supply lost in the next 30 ms |
| 3 | 15 (`E837`) | 30 ms after step 2 (`F411` waits 30 ms) | Complete |

The fire plan in byte 0 is what would fire, not what did. A rear impact stores the plan too, and fires nothing. What fired follows from the level times and the pulse counts.

#### Records written by the firmware in the emulator

No record of a real crash has been read. The firmware itself wrote these records: the emulator ran the 1 ms calculation `AEBA` together with the fire task `E79F` on made-up pulses (tool `firetask.py`). The pulse is half sine-squared and equal on both accelerometers. Bytes 1-3 are the counter.

| Pulse | Flags in the calculation, ms | Record |
|---|---|---|
| Peak 50 counts, 80 ms | Wake-up 19, level 1 at 20, levels 2 and 3 at 21 | `3C .. .. .. 02 02 02 00 00 00 00 06 06 20 AA 01` |
| Peak 25, 100 ms | Wake-up 34, level 1 at 36, level 2 at 37, level 3 at 42 | `3C .. .. .. 03 03 08 00 00 00 00 06 06 20 AA 01` |
| Peak 20, 120 ms | Wake-up 49, level 1 at 53, level 2 at 55, no level 3 | `3C .. .. .. 05 06 00 00 00 00 00 00 00 20 AA 01` |
| Peak -60, 80 ms (rear) | Wake-up and rear flag at 48 | `3C .. .. .. 00 00 00 AA 00 00 FF 00 00 20 AA 01` |
| Peak 50, 80 ms, input 1006.6 never active | As the first row | `3C .. .. .. 02 02 02 00 00 00 FF 00 00 2F AA 01` |
| Peak 50, 80 ms, input 1006.6 active 13 ms after the wake-up | As the first row | `3C .. .. .. 02 02 02 00 00 00 0D 06 06 2C AA 01` |

| Limit of this test | Effect |
|---|---|
| The output chip is not modelled: its transfer routines `AB62` and `AB6A` return at once | Bit 7 of byte 13 is never set |
| The fire task gets 350 instructions per ms. The real share is not measured: about 250 to 500 at a 4 MHz bus | A stored time changes by 1 ms at most |
| Input 1006.6 is a made-up function of the integral | Byte 10 and the pulse counts show the logic, not the real sensor |

### Fault entry

| Byte | Content | Level |
|---|---|---|
| 0 | internal fault code; FF = free | certain |
| 1 | count of repeats | certain (CE23-CE2C) |
| 2-4 | low 3 bytes of the seconds counter (1 s steps, high byte first) at the first time | certain (CDE2, CDFD-CE09) |
| 5-7 | same, when the fault went away; FF = still present | certain (CE48-CE54, C928-C93A) |

### Stop reasons

Byte `0FB7` starts as `FF`. A stop (a deliberate halt followed by a reset) clears its bit, so a bit of 0 means that this stop happened at some time.

| Bit | Source | Meaning |
|---|---|---|
| 0 | A4F7 | stack guard overwritten |
| 1 | A504 | 1 ms task ran too long |
| 2 / 3 | AA02 / AB2B | output chip did not answer right, three tries |
| 4 | E4B9 | start-up (boot) sequence came back where it must not |
| **5** | **D9CB** | **accelerometer self-test: wait for input 1006.7 took longer than 200 ms. This bit is 0 on this car: the stop happened** |
| 6 | E15F | clock / timer test failed |
| 7 | A170 | stop during early start-up |

Bit 5 is history without a date. The fault memory of this car is empty, so it is not an active fault.

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Crash detection](02-crash-detection.md) | [Contents](../README.md#the-documentation) | Next: [Diagnosis](04-diagnosis.md)
