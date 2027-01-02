# Airbag module

The airbag module of the BMW Z3 is a Temic `ZAE2` with a Motorola 68HC11KA4 MCU (microcontroller: processor and memory on one chip). It does stand-alone crash detection with two accelerometers (acceleration sensors): no speed signal was found in its code. It has four firing circuits, for two belt tensioners (pretensioners: they pull the belt tight) and two airbags. Diagnosis is DS2 (BMW's diagnosis protocol of the 1990s) on the K-line (the single diagnosis wire). These pages describe the firmware (the program in the module) and the memory. They come from a dump (a copy of the memory, read out of the module) and a disassembly (the firmware turned back into readable processor instructions) of one unit, the module of this car. "This car" is the one car that was studied: a European Z3 of model year 1998 with the four-cylinder engine.

> [!CAUTION]
> The module fires airbags and belt tensioners.
> - Never send a write command (`07`, `09`, `0F`, `81`) to a module.
> - The module has an **undocumented factory/programming mode** on the diagnosis line. It needs no login and no unlock. One diagnosis command stops crash monitoring, so the module will not fire the airbags in a crash; the full mode can rewrite protected memory and run code on the module. **Do not try to enter it, and do not send a module unknown commands or raw text**, above all one fitted in a car. The exact commands are left out of this copy on purpose.
> - **There are two command channels on the one wire.** Besides the normal DS2 **hex** commands, the module also reads **plain ASCII text** — a completely different command set that belongs to the mode above. The two could hardly be more different, so stray text, a tool left in a terminal mode, or bytes meant for another unit can trip the text channel by accident, with no normal reply to warn you. See [Diagnosis](04-diagnosis.md#two-command-channels-on-one-wire).

| Item | Value |
|---|---|
| Module | Temic `ZAE2`, BMW 8374798, made in week 48 of 1997 |
| Firmware | `ZAE2 v3.8`, software 38, 24 KB |
| MCU | Motorola 68HC11KA4, 4 MHz bus |
| Memory | RAM 768 bytes, EEPROM (memory that keeps its content without power) 640 bytes, firmware 24 KB (`A000-FFFF`) |
| Protects | Driver and passenger: one airbag and one belt tensioner each |
| Crash parameter set (crash set) | BMW set `e36_7`, European airbag rule (`ece`) |
| Crash record | Empty. This module has never recorded a crash |
| Diagnosis | BMW DS2, address `A4`, 9600 baud, 8 data bits, even parity |
| Connector | `X74`, 50 pins |

Figure 1 shows the system.

```mermaid
flowchart LR
  ACC["Two accelerometers<br/>in the module"]:::device --> CALC["Crash calculation<br/>every 1 ms"]:::service
  MAT["Seat mat<br/>passenger"]:::device --> CALC
  SET[("Settings<br/>two copies")]:::data --> CALC
  CALC --> Q{"Hard<br/>enough?"}:::guard
  Q -- "yes" --> FIRE["Fire routine"]:::service
  FIRE --> TEN["Two belt tensioners"]:::device
  FIRE --> BAG["Two airbags"]:::device
  FIRE --> REC[("Crash record")]:::data
  FIRE -- "30 ms pulse" --> ZKE["Body module<br/>unlock, hazard lights"]:::host
  MAIN["Self-tests<br/>every 500 ms"]:::service --> FLT[("Fault memory")]:::data
  MAIN --> LAMP["SRS warning lamp"]:::device
  FLT --> TOOL["Tester"]:::host
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
  classDef person fill:#f3e8ff,stroke:#9333ea,color:#111827
```

*Figure 1: The airbag system*

The details are on four reference pages.

| Page | Read it for |
|---|---|
| [Crash detection](02-crash-detection.md) | The calculation, the thresholds (the values that trigger a firing), the crash curves, the accelerometers and each value of the crash set |
| [Settings and memory](03-settings-memory.md) | The coding (equipment flags), seat occupancy mat (SBE), belt buckles, calibration, memory map and crash record |
| [Diagnosis](04-diagnosis.md) | The commands, the status bytes and every fault code |
| [Program](05-program.md) | The start-up (boot), the main loop, the 1 ms task, and the inputs and outputs |

## How this manual was made

| Source | Used for | How it was checked |
|---|---|---|
| The memory of the module, read in the car over the K-line on 2027-01-01: firmware, EEPROM and RAM | Everything about the firmware and the settings | The start-up check of the module, run on the firmware dump, gives the stored value |
| An own disassembly of the firmware | Every statement marked "certain" | Read from the code, with the address beside it |
| An emulator (a PC program that runs the firmware instruction by instruction) that runs the real routines | Crash curves, firing choice, fault classes, crash signal | 144 of 144 settings cells equal the saved RAM. No input gives no crash |
| BMW's diagnosis and coding data, `ZAE2.PRG` and `ZAE2.C05` | The names of EDIABAS jobs (named diagnosis requests), flags, status bits and crash sets | The firmware agrees with the names |
| BMW wiring manuals of model years 1998 and 2001, and TIS (BMW's repair instructions) | Connections, safety rules | Two manuals agree on every shared pin |
| Sent to the car | Identity, fault read, status read, coding read, login and memory read | Done on this car |
| Never sent or done | Any write command, the fault clear, the factory mode, a crash, a bench reading | Known from the code only |

"Likely" and "(TBC)" mark what is inferred or not checked.

## Other modules

These pages describe one unit: part 8374798, hardware 02, software 38, coding index 5, crash set `e36_7`, European setting. The table says how far they reach.

| The other module | What applies |
|---|---|
| 8374798 with software 38 | Everything, except the values of this car: coding, calibration, counters and records |
| 8374798 with another software number | The connector, the commands and the fault codes likely apply. The addresses do not (TBC) |
| Another `ZAE2` part number | Not known (TBC) |
| `MRSZ3` and `MRSZ4`, with the brown socket | Nothing. It is another system |

**Report your module.** Run `tools/scan.py` on your own EEPROM copy and open an issue of the type *Report your module* in this repository. The normal output holds no chassis number and no serial number. Every report extends the table above.

## What is fitted in this car

The coding says what the module must expect. The table compares it with what the firmware can do.

| Part | In this car | What the firmware does |
|---|---|---|
| Driver airbag, driver tensioner | Yes | Tests and fires them |
| Passenger airbag, passenger tensioner | Yes | Tests them. Fires them when the seat is occupied |
| Seat mat, passenger | Yes | Decides if the seat is occupied |
| Belt buckle switches | No | Ignores the belts. See [Belt buckle switches](03-settings-memory.md#belt-buckle-switches) |
| Side airbags | No | The code is there, but nothing can start it in this version |
| Child seat detection | No | Could switch the passenger airbag off |

The settings are in three groups, each stored twice. The coding says which parts the car has. The crash set holds the thresholds for the car model. The calibration holds the values of this one module. When the two copies of a group differ, the module uses built-in values for that group and stores a fault.

## From ignition on to ready

After ignition on, the module runs its self-tests before it starts to protect. It resets itself (restarts its processor) four times on the way, to begin each stage clean. Figure 2 shows the states.

```mermaid
stateDiagram-v2
  [*] --> Start: ignition on
  Start --> SelfTest: settings loaded
  SelfTest --> Ready: all tests done
  SelfTest --> Start: a basic test stops, no limit on tries
  SelfTest --> Blocked: accelerometer test fails
  Start --> Blocked: crash set not valid
  Ready --> Crash: delta-v integral reaches 125
  Crash --> Ready: fire routine done
  Ready --> Off: ignition off, counter saved
  Blocked --> Off: ignition off
  Off --> [*]
```

*Figure 2: The states of the module*

| State | Protected | SRS warning lamp | Diagnosis |
|---|---|---|---|
| Start-up and self-test | No | On (likely) | No answer |
| Ready | Yes | Off, or on when a fault is stored | Answers |
| Crash | Yes, it fires | - | No answer |
| Blocked | **No** | On | Answers |

**Read the lamp like this.** When the lamp goes out after the start-up, the module completed its start-up and is ready. A lamp that never goes out means a stored fault, a blocked module, or a start-up that keeps failing. The [stages of the start](05-program.md#stages-of-the-start) give the details.

## How it judges a crash

Each ms the firmware adds the new sample of each accelerometer to a delta-v integral (the crash sum: a running sum of acceleration) and takes the sample that leaves the window out again. A short pulse decays before the integral reaches a threshold. A crash pulse keeps the integral rising, past these levels in order.

| Step | Integral in a normal crash pulse | What happens |
|---|---|---|
| Algorithm wake-up | 125 | The fire routine starts. Nothing fires yet |
| Level 1 | Above 146 | Belt tensioners |
| Level 2 | Above 154 | Airbags with the US setting |
| Level 3 | Above 158, later 198, then 284 | Airbags with the European setting, which this car has |

Figure 3 shows the levels for three simulated pulses. The real firmware made these curves.

[![Crash sum and limits for three simulated pulses](../figures/crash-curves.svg)](../figures/crash-curves.svg)

*Figure 3: Three simulated pulses, and how the crash sum climbs to the limits*

- **Hard crash:** the tensioners fire at 20 ms and the airbags at 21 ms.
- **Long soft crash near the threshold:** only the tensioners fire.
- **Hard knock:** nothing fires.
- **Rear impact:** nothing fires. The module records it and still sends the crash signal.

The numbers are counts of the firmware, not km/h. [Crash detection](02-crash-detection.md) has the map of all pulses, the crash set and the scale.

### The US and the European setting

The setting moves only the airbags. The tensioners fire at level 1 in both cases.

| Setting | Airbags fire at | In the simulation |
|---|---|---|
| `us` | Level 2 | 0 to 12 ms earlier than `ece` |
| `ece` (this car) | Level 3 | In 9 of 315 pulses, all near the threshold, `us` fires the airbags and `ece` does not |

## Who is protected

### Passenger seat

The passenger side fires only when the seat mat reports a person. Every doubt counts as a person: a missing signal, a faulty mat or an unclear message. An empty seat keeps the passenger airbag and tensioner from firing.

### Belt buckle switches

The module does not know if a belt is buckled in this car. No buckle switch is coded, so the firmware ignores the buckle state. With switches coded, an open driver belt stops the tensioner and fires the airbag earlier. [Settings and memory](03-settings-memory.md#belt-buckle-switches) has every combination.

The switches exist in the North American Z3, on pins 8 and 12. The European manual shows no switch on them. A switch must be coded before it is connected. The module stores a fault when it measures a switch that is not coded.

## What happens after a crash

1. The tensioner outputs switch off after 6 ms. Each airbag output switches off after 6 ms with input `1006.6` active. All outputs are off 50 ms after the last start.
2. The module writes a [crash record](03-settings-memory.md#crash-record) of 16 bytes. There is room for three. No acceleration curve is stored.
3. It sends the crash signal: one pulse of 30 ms.
4. The body module sees the pulse, unlocks the car, flashes the hazard lights and switches on the interior light for 16 minutes.
5. The airbag module returns to normal work.

Both ends of the crash signal are read from code.

| End | What the firmware does | Level |
|---|---|---|
| Airbag module | `F411` sets output bit `B3.2` for 30 ms after the fire routine, when any level or a rear impact was seen | Certain. That this bit drives pin 34 is likely |
| Wire | `X74` pin 34 to the body module, connector X13253 pin 7 | North American manual 1998 |
| Body module | A filter (`87C3`) accepts the signal after about 0.5 ms. The locking task (`B886`) then starts crash mode | Certain. The time is likely |
| Condition | The ignition was used since the last front door opening | Certain |

## Warning lamp and faults

The main loop runs the tests every 500 ms. A fault must stay for a while before it counts, so a short contact problem does not light the lamp.

| Fault | Stored after | Lamp | Ends after |
|---|---|---|---|
| Igniter (squib) circuits, seat mat, buckles, internal faults `64` to `69`, `80` to `B1`, `C2`, `C3` | 2.5 s | On until the fault memory is cleared | About 12 s without the fault |
| Supply too low (`03`) | 20 s | On while the fault is there | About 14 s |
| Side sensors `55` to `58`, internal faults `6A` to `7F`, memory write fault `C4` | 2.5 s | On while the fault is there | About 14 s |
| The warning lamp itself (`01`, `02`) | 20 s | No lamp | About 12 s |
| Faults from the start-up tests | At once | As in the rows above | As above |

The times follow from the counters in the code (`CCA3`, `CD28`). The lamp also lights when all ten slots of the fault memory are used. [Diagnosis](04-diagnosis.md#fault-codes) lists every code.

A wiring fault in one circuit does not block the others. Only an invalid crash set or a failed accelerometer test blocks all firing.

### What the lamp shows and what it does not

The lamp is an indicator. It does not switch anything. The facts come from the code and from a simulated start-up of the real firmware. Nothing here was tested on the car.

| Moment | Lamp | Level |
|---|---|---|
| From power-on until the self-test starts, about 1.5 s | The firmware sends no lamp command. The state is not known | Not known |
| During the self-test | Switched on. The program also checks that the lamp answers | Certain. That it stays on to the end is likely |
| End of the self-test | Switched off, also when the module is blocked or has a fault | Certain |
| Normal work, every 500 ms | On with a stored fault of a lamp class, with ten stored faults, or when the lock (BMW: Verriegelung) was never set | Certain |

- **The lamp does not gate the firing or the diagnosis.** A module with the lamp on still fires its good circuits and still answers.
- **A blocked module has no lamp rule of its own.** The lamp lights because every cause of a block also stores a fault: `C3`, `82`, `83` or `64` to `67`.
- **A clear puts the lamp out, also when the cause is still there.** The lamp goes off 1 to 1.5 s after the command. A fault that is tested during normal work comes back about 4 s after the command. A fault that is tested only at start-up (`80` to `83`, `88`, `8A` to `B1`, `C2`, `C3`) comes back at the next start-up.
- **So a dark lamp right after a clear proves nothing.** Wait, switch the ignition off and on, and read the faults again.
- **A crash record alone does not light the lamp.** One or two clean records store no fault. Fault `C2` needs three records, or a record with one of its error bits 0 to 3.
- **Fired igniters normally do light it.** After a crash the module tests the circuits again. A fired igniter likely reads as open, which stores "resistance high". So check a used module for crash records, not only for a dark lamp.

## Read the module safely

| Action | EDIABAS job | Risk |
|---|---|---|
| Identify it | `IDENT` | None |
| Read the faults | `FS_LESEN` | None |
| Read the live state and each test | `STATUS_LESEN` | None |
| Read the coding | `AUSSTATTUNG_LESEN` | None |
| Read the memory | `SG_LOGIN`, then `SPEICHER_LESEN` | None known. It was used on this car |
| Clear the faults | `FS_LOESCHEN` | Erases the evidence. Save the faults first |

INPA (BMW's factory diagnosis program) offers only these EDIABAS jobs. [Diagnosis](04-diagnosis.md) explains the other commands and why to leave them alone.

## Connections

The table comes from two BMW wiring manuals of model year 1998: the North American one (PDF pages 124 to 129) and the European one (four-cylinder edition, PDF pages 142 to 146). The drawings of both agree on every pin that both show. `X74` is yellow on the harness side and sits below the centre console. "Used" says what the coding of this car expects.

| Pin of `X74` | Signal | Goes to | Used |
|---|---|---|---|
| 1, 2 | Driver tensioner | G12 | Yes |
| 3, 4 | Passenger tensioner | G13 | Yes |
| 5 | Supply | Fuse 41 | Yes |
| 6 | Ground | Ground | Yes |
| 7 | Warning lamp | Instrument cluster | Yes |
| 8 | Passenger belt switch | S59 | No |
| 9 | K-line | Data link connector D100, pin 20 (TXD). The module has no RXD wire | Yes |
| 10, 11 | Driver airbag, plus and minus | Contact ring, then G5 | Yes |
| 12 | Driver belt switch | S58 | No |
| 13, 14 | Passenger airbag, plus and minus | G6. A cut-off switch S559 can sit in this line | Yes |
| 15 | Seat mat | Seat occupancy detector A113, pin 3 | Yes |
| 16 to 19 | Side airbags | G14, G15 | No |
| 20, 21 | Side impact sensors | B78, B79 | No |
| 34 | Crash signal | Body module ZKE IV | Yes |

- **The pin list of the European manual is one number too high.** It counts from 2 to 51, and the plug has 50 pins. Use its drawings, which give the numbers in the table.
- The seat occupancy detector has its own supply, so it can fail apart from the airbag module.
- The igniter plugs have shorting bridges. They short the igniter when the plug is open.
- The 2001 manual adds second-stage airbags (pins 26, 27, 33, 40) and a battery safety terminal (pins 49, 50). This module has no code for them.

## Quick guide

| You want to | Do this | Read |
|---|---|---|
| Know why the warning lamp is on | Read the faults with a diagnosis tool (tester) that speaks BMW DS2, such as INPA. Save them before you clear anything | [Warning lamp and faults](#warning-lamp-and-faults), [Fault codes](04-diagnosis.md#fault-codes) |
| Work near an airbag, a belt tensioner or the module | Follow BMW's safety rules first | [Before you work on the system](#before-you-work-on-the-system) |
| Buy a spare module | Take the same part number and software number, with a black socket and no crash record. It must then get the coding of the car | [Spare or replacement](#spare-or-replacement) |
| Know what the module did in a crash | Read the crash records | [Crash record](03-settings-memory.md#crash-record) |
| Know if these pages fit another module | Compare the part number and the software number | [Other modules](#other-modules) |

## Before you work on the system

The rules are BMW's own, from the repair instructions in TIS. They apply to every part of the system, also to the module.

| Rule | Source |
|---|---|
| Switch the ignition off and take the key out before any work near airbag parts, such as door trims, interior trims and the instrument panel | RA 1046943, *Safety instructions for working on cars with airbag systems* |
| Work on an airbag part only with the battery disconnected, the negative post covered, and the plug to the gas generator disconnected | RA 1090407, *Safety regulations for handling airbag system components* |
| With only the battery disconnected, wait 1 minute before the work starts. This is BMW's time for cars from 9/93, so for every Z3. Older cars need 30 minutes | RA 1090407 |
| Test airbag parts electrically only while they are fitted, and only with the BMW tester | RA 1090407 |
| Do not refit a part that fell from more than 0.5 m. This includes the module | RA 1090407 |
| Never repair a part. Replace it | RA 1090407 |
| Keep airbag parts below 75 degrees C, and free of cleaning agents and grease | RA 1090407 |
| Put a removed airbag down with the cushion up. Do not leave it where others can reach it | RA 1090407 |

- **A bench reading is outside these rules.** BMW allows electrical tests only on fitted parts. [Spare or replacement](#spare-or-replacement) says what a bench reading needs and what it risks.
- **TIS gives no rule about an ohmmeter on an igniter.** The rule above covers it: no own electrical test on an airbag or a tensioner.

## Spare or replacement

The parts catalogue gives this chain: `8374798`, `8386131`, `8386192`, `6908896`, `6910677`, `6922954`.

| Part number | What it is | As a spare |
|---|---|---|
| 8374798 | The module of this car, without side airbags. Ended 06/1999 | Best. Same firmware and memory map, if the software number is 38 |
| 8386131 | The next one in the chain. Listed for the Z3 1.8 of 09/1996 to 04/1998 | Second choice. Its dates fit this car. Firmware and socket not seen (TBC) |
| 8386192 | `MRSZ3`, airbag and side airbag, from 03/1999 | No. Brown socket. BMW had it replaced by 6908896 for side sensor faults 16 and 17 (TIS 1068578) |
| 6908896 | `MRSZ3`. Listed for the Z3 1.8 of 04/1999 to 07/2001 | No. Brown socket with other keying |
| 6922954 | `MRSZ4`. Listed for the Z3 1.8 from 07/2001 | No. Brown socket. Its keying is not seen from the front (TBC) |

- **Buy by the socket colour.** Black fits the yellow plug of this car. Brown belongs to the later cars. See [The two sockets](#the-two-sockets).
- **The pin numbers match, the socket does not.** The North American manual of 2001 (PDF pages 137 to 139) gives every wire of this car the same pin. New functions use pins that are empty here: 26, 27, 33, 40, 49 and 50.
- **Fuse 41** is 15 A in the manuals of 1998 and 7.5 A in the manual of 2001.
- **A later module** has an on or off setting for the second airbag stage, side airbags, battery cut-off and buckle switches.
- **Ask if the donor car has crashed.** A forum user bought an `MRSZ4` with stored crash data, and NCS (BMW's coding program) could not code it ([Bimmerforums 2498920](https://www.bimmerforums.com/forum/showthread.php?2498920-Airbag-MRSZ3-gt-MRSZ4-questions65776910678)).
- **Bench reading needs three pins:** 5 supply, 6 ground, 9 K-line. The same thread used these pins on an E39 `MRSZ4`.
- **What a bench reading stores.** In a simulated start-up with nothing connected, the module stores "resistance high" for each coded circuit (`15`, `17`, `19`, `1B`) and later likely a seat mat fault (`3D`). A locked module lets these be cleared. They come back after about 4 s while the circuits are open. Not tested on a real module.
- **Keep the module still, level and on a steady 12 to 14 V, from before power-on.** A start-up with a wrong accelerometer zero point stores `82` or `83` and blocks the module. A start-up with input `1006.6` active stores `88`. A locked module refuses to clear these codes.
- **Read the faults before every clear**, and save them.
- **Never copy the whole memory to another module.** It holds the [calibration](03-settings-memory.md#calibration) of one unit.
- **Never fit a used module as it is.** Another car can have another crash set, and the lamp does not show that.

### The two sockets

Seen from the front, with the metal lid on top. The facts come from seller photos, not from parts in the hand.

| Point | 8374798 | 6908896 |
|---|---|---|
| Socket | Black | Brown |
| Plug of the car | Yellow, 50 pins (manuals of 1998) | Natural colour, 50 pins (manual of 2001) |
| Large slots in the middle | Same place | Same place |
| Small slot, top right | At the end of the rail | Further in, with a block after it |
| Small slot, bottom right | Present | Absent, the rail is solid |
| Ribs in the right end | Two | None seen |
| Contacts | Only the used ones are fitted | Nearly all fitted |
| Mounting ears | Three | Three, in the same layout |
| Fourth fixing point | Separate metal bracket | Hole in the lid |

- **Do not force or cut the plug.** The keying keeps the wrong module out.
- **Not tested:** nobody has tried the yellow plug in a brown socket (TBC).
- **Sources:** [8374798 socket](https://prussianmotors.com/products/bmw-e36-3-series-5-series-z3-e38-e39-airbag-sensor-module-used-oem-8374798), [8374798 with its yellow plug](https://properparts.co/products/bmw-z3-airbag-module-8374798), [6908896](https://properparts.co/products/bmw-z3-m-roadster-m-coupe-srs-restraint-airbag-control-module-6908896), [8386192](https://properparts.co/products/bmw-z3-m-3-0-2-8-coupe-roadster-srs-airbag-crash-safety-module-8386192).

## Words used here

| Word | Meaning |
|---|---|
| Accelerometer | An acceleration sensor chip. It measures how hard the car brakes or is pushed |
| ADC | Analog-to-digital converter. It turns the sensor voltage into a number |
| Belt tensioner | Pretensioner. A small charge that pulls the belt tight |
| Circuit | One igniter with its two wires. The firmware numbers them 0 to 3 |
| Coding | The equipment flags. They say which parts the car has |
| Delta-v integral | The running sum of acceleration over a time window. The figures call it crash sum |
| DS2 | BMW's diagnosis protocol on one wire |
| Dump | A copy of the memory, read out of the module |
| ECE | The European rule set. In this module: airbags at level 3 |
| EEPROM | Memory that keeps its content without power |
| Firmware | The program in the module |
| Igniter | Squib. The electric primer of an airbag or a belt tensioner. BMW calls the part with its charge a gas generator |
| INPA, EDIABAS | BMW's factory diagnosis program and the layer below it. An EDIABAS job is one named request, such as `FS_LESEN` |
| K-line | The single diagnosis wire |
| Lock | BMW: Verriegelung. Three bytes that the factory writes once. They protect the crash records |
| MCU | Microcontroller: processor and memory on one chip |
| MRSA | BMW's short name for the side impact sensors |
| NCS | BMW's coding program |
| Safing sensor | A mechanical switch that must also close before something fires |
| SBE, KSE | BMW's short names for the seat occupancy mat and the child seat detection |
| Threshold | A value that the delta-v integral must pass |
| TIS | BMW's repair instructions |
| ZKE | The body module: central locking, windows, interior light |

## Not known yet

| Point | How to settle it |
|---|---|
| Type of the accelerometers, so the size of one ADC count is only an estimate. See [Accelerometers](02-crash-detection.md#accelerometers) | Read the markings on the two parts on the circuit board. The later module has `BAX50`, see [the board of the later module](02-crash-detection.md#the-board-of-the-later-module) |
| If input `1006.6` is a mechanical safing sensor, and the angle of the accelerometers | Look at the circuit board |
| Meaning of input `1006.7`, which the self-test waits for | Trace the circuit board |
| Cause and date of the old stop in the self-test. See [A stop during the start](05-program.md#a-stop-during-the-start) | It cannot be read from the memory |
| `0F0A` = `03`, byte 1 of the crash set, the unnamed flag bits | Compare with another unit |

## Forensics of a used module

A module from a breaker often comes from a crashed car. `scan.py -forensics` tells what its EEPROM shows, and `-rebuild` fits crash pulses to each record. Both read a dump file only.

| Job | Command | Needs |
|---|---|---|
| Forensics report | `python3 tools/scan.py other-module.bin -forensics` | The 640-byte EEPROM of that module |
| Report with fitted pulses | `python3 tools/scan.py other-module.bin -rebuild` | Also `program.bin` (and an `eeprom.bin`) of a module with software 38 in the dump folder. About 20 s per record |
| Make a test record | `python3 tools/firetask.py` | The three memory files. The firmware writes a crash record into the emulated EEPROM |

| Part of the report | Source | Level |
|---|---|---|
| Time of operation, time with supply after each crash | Operating counter, bytes 1-3 of the record | Certain |
| Time from ignition-on to the crash | Crash time minus the saved counter, only when the saved counter is older than the crash | Likely. The firmware saves the counter when the supply is low for 20 ms (`A5C9`, `CFB3`). With no save after the crash, the saved value is the end of the trip before. After a save the value is lost: the record holds total operating time, not time since ignition-on |
| Kind of crash, highest level, what was commanded | Bytes 0 and 4-7 | Certain |
| Whether each airbag got its pulse | Bytes 10-13 | Certain for the count; that input 1006.6 carries the igniter current is likely |
| Supply lost in the crash | A record without byte 14 or byte 15 | Certain for the write order |
| Faults before and after the crash | Fault memory | Certain within 4660 h |
| Cleared fault memory, edited records | Records out of order, fired airbags with no open-circuit fault, fault `C2` with no cause | Estimate |
| Deceleration and speed change | Fitted pulses, scale 0.51 to 0.72 g per count | Estimate with a wide range |

The module stores nothing after the firing point. The speed lost up to that point is the firm part of the fit; the speed of the whole crash stays open at the top. Test on the own-car dump with a record that the firmware wrote for a 25-count, 100 ms pulse: the fit gives a peak of 18 to 41 counts over all lengths (23.5 to 29 at 100 ms) and 6 to 13 km/h lost at level 3.

Bench reading of a bought module: without igniters on its outputs the firmware stores open-circuit faults in about 2.5 s (estimate from the fault counters: +16 per 500 ms, stored at 80). They add to its fault memory. Read with loads of about 2 to 3 ohm on the four outputs, or accept the new faults and note the time.

## Upkeep

The facts come from one module. After a change of the module, read `IDENT` and the coding, and compare them with the table at the top. Another software number means other firmware, and then the addresses on these pages do not apply.

## Troubleshooting

| Symptom | Cause | Recovery |
|---|---|---|
| The lamp never goes out after the start-up | A stored fault, or the start-up never completes | Read the faults. No answer from the module means that the start-up keeps failing, or that it has no supply |
| The lamp is on, and the fault memory shows an internal fault | Codes from `64` up. The text is the same for all | [Fault codes](04-diagnosis.md#fault-codes) names the group |
| Fault with internal code `C3`, lamp on | The two copies of a settings block differ, or the crash set fails its checksum (a sum that shows if the data is intact) | See [Loading and checks](03-settings-memory.md#loading-and-checks). The module does not repair a copy |
| Fault `C2` | Three crash records are stored, or a record has error bits | The module still fires. Replace the unit after a crash |
| Clearing faults gives `A2` | The lock is set and a fault with internal code `64` or higher is stored | This is normal protection |

---

[Contents](../README.md#the-documentation) | Next: [Crash detection](02-crash-detection.md)
