# BMW E36 / Z3 Temic ZAE2 airbag module: firmware and diagnosis reference

A technical reference for the **Temic ZAE2** airbag control module, BMW part
`65.77-8374798`, software 38: the module of the early BMW Z3, without side airbags
([which cars](#which-cars)). It describes the firmware (the program in the module), the EEPROM
(the memory that keeps the coding, the faults and the crash records) and the DS2
diagnosis protocol on the K-line (the single diagnosis wire).

It is written for mechanics who are at home with a laptop: you use INPA, you read
hex, and you may want to look at a dump (a copy of the memory) of your own module.
A technical term gets a short explanation in parentheses where it first appears, so
nobody is left behind.

[![Delta-v integral and thresholds for three simulated pulses](figures/crash-curves.svg)](docs/02-crash-detection.md#crash-curves)

| Item | Value |
|---|---|
| MCU (the processor chip) | Motorola 68HC11KA4, 4 MHz bus |
| Memory | RAM 768 bytes, EEPROM 640 bytes (`0D80`-`0FFF`), firmware 24 KB (`A000`-`FFFF`) |
| Diagnosis | BMW DS2, address `A4`, 9600 baud, 8 data bits, even parity |
| Firing circuits | Four: driver and passenger airbag, driver and passenger belt tensioner |
| Crash detection | Two accelerometers in the module, one calculation every 1 ms, no outside signal |
| Source | One module, read in the car. Own disassembly, checked with an emulator |

This is independent research for **diagnosis, service and repair**. It is not
affiliated with or endorsed by BMW. It holds no BMW firmware, no memory file and no
disassembly listing. [NOTICE.md](NOTICE.md) says exactly what is here and what is not.

> [!CAUTION]
> An airbag module fires live pyrotechnics.
> - Follow [BMW's safety rules](docs/01-overview.md#before-you-work-on-the-system) before you touch the system.
> - Never power a module on the bench with an airbag or a belt tensioner connected.
> - Never send a write command or the factory command to a module. [Diagnosis](docs/04-diagnosis.md) names them.
> - A cleared fault memory or a cleared crash record does not make a module good.
>
> Everything here is at your own risk. A competent technician finishes work on a safety system.

## Quick start

You need Python 3 and nothing else. Try the read-out on a made-up image first:

```
python3 tools/make_sample.py
python3 tools/scan.py dump/sample-eeprom.bin
```

Then read your own module. Copy its EEPROM (640 bytes, `0D80`-`0FFF`) to
`dump/eeprom.bin` and run:

```
python3 tools/scan.py dump/eeprom.bin
```

To read it you need a K-line adapter on a laptop (on this car a USB adapter). The K-line
is the single diagnosis wire, pin 20 (TXD) of the round 20-pin diagnosis socket. The module
has no RXD wire, so it needs no ADS interface. The EDIABAS jobs are `SG_LOGIN`, then
`SPEICHER_LESEN`: [Reading the memory](docs/04-diagnosis.md#reading-the-memory) has the
steps. This repository holds no tool that reads a module.

## What you can look up

| Question | Page |
|---|---|
| Which commands does the module answer, and what are the frames? | [Diagnosis](docs/04-diagnosis.md#frame-layouts) |
| How do I decode an answer byte by byte: identity, faults, status, coding, lock, crash record? | [Diagnosis](docs/04-diagnosis.md#decoding-the-answers) |
| How do I read the RAM, the EEPROM and the firmware out of my module? | [Diagnosis](docs/04-diagnosis.md#reading-the-memory) |
| What does each EEPROM byte mean? | [Settings and memory](docs/03-settings-memory.md#eeprom-map) |
| What is in a crash record? | [Settings and memory](docs/03-settings-memory.md#crash-record) |
| What do the internal fault codes from `64` up mean, which INPA shows as one text? | [Diagnosis](docs/04-diagnosis.md#internal-faults) |
| How does the firing decision work, and what do the 80 crash parameters do? | [Crash detection](docs/02-crash-detection.md) |
| How is the firmware built: memory map, interrupt vectors, start-up, main loop? | [Program](docs/05-program.md) |
| Why is the SRS warning lamp on, and what does a dark lamp prove? | [Overview](docs/01-overview.md#warning-lamp-and-faults) |
| Can I fit a used module? | [Overview](docs/01-overview.md#spare-or-replacement) |
| Does this fit my module? | [Overview](docs/01-overview.md#other-modules) |
| How far can I trust a statement? | [Overview](docs/01-overview.md#how-this-manual-was-made) |

## The documentation

1. [Overview](docs/01-overview.md): the system, how the pages were made, the states, the connector, service notes
2. [Crash detection](docs/02-crash-detection.md): the algorithm, the thresholds, every crash parameter
3. [Settings and memory](docs/03-settings-memory.md): the coding, the calibration, the EEPROM map, the crash record
4. [Diagnosis](docs/04-diagnosis.md): the K-line, the DS2 commands and frames, the memory read-out, every fault code
5. [Program](docs/05-program.md): the memory map, the interrupt vectors, the start-up, the main loop, the 1 ms task

Conventions: a value in code font (`0E6A`, `A4`) is hexadecimal. A plain number is
decimal. Each statement carries its evidence: "certain" is read from the code,
"likely" is inferred, "(TBC)" is not checked.

[`data/`](data/) holds the fault codes, the EEPROM map and the crash parameters as CSV files.

## Tools

The tools in [`tools/`](tools/) work offline on dumps that you made from your own
module and put in [`dump/`](dump/). They hold no BMW code and no data.

| Tool | What it does |
|---|---|
| `scan.py` | Decodes an EEPROM dump: identity, coding, redundant copies, checksums, faults, crash records, stop reasons |
| `scan.py -forensics` | Tells what a used module went through: operating time, each crash, what fired, faults before and after, signs of editing. `-rebuild` adds crash pulses fitted to each record (an estimate). [Sample report](tools/sample-forensics.txt) |
| `emu11.py` | A small 68HC11 emulator. It runs routines of your own firmware dump |
| `crashsim.py` | Runs the crash calculation of your firmware dump on synthetic acceleration pulses |
| `firetask.py` | Runs a whole synthetic crash on your firmware dump, fire task included, until the firmware has written its crash record |
| `sweep.py`, `charts.py` | Draw the two charts again from your own dump. They write into `dump/`; `charts.py -out figures` replaces the committed ones |
| `make_sample.py` | Builds a synthetic EEPROM image, to try `scan.py` without a module. [Sample output](tools/sample-output.txt) |

No tool reads, writes or commands a module. [tools/README.md](tools/README.md) has the details.

## Which cars

The ZAE2 `8374798` has one airbag and one belt tensioner for each front seat. BMW
fitted it until 06/1999. Later Z3s have the `MRSZ3` and `MRSZ4` modules with a brown,
differently keyed socket. They are another system, and these pages do not cover them.

All facts come from **one module** in a European Z3 of model year 1998. "This car" in
the text is that car.

For the E36: the module reports BMW's series code `04` (E36), and a parts seller lists the
same part number for the E36. No module from an E36 saloon, coupe or touring was checked (TBC).

## Help wanted

- **Report your module.** Open an issue of the type *Report your module* with the output of `scan.py`. It holds no chassis number and no serial number.
- **A photo of an open ZAE2 board**, with the markings of the two accelerometers, would settle the size of one acceleration count.
- **A K-line trace** of a fault read (`04`) and a status read (`0B`) on a module with a stored fault would confirm the decoding on real hardware. So far it rests on the code and the emulator.
- The [open questions](docs/01-overview.md#not-known-yet) list the rest.

Do not post memory files, firmware or BMW documents in this repository.

## Licence

Code in `tools/`: MIT, see [LICENSE](LICENSE). Text, figures and data: CC-BY-4.0, see
[LICENSE-docs](LICENSE-docs).
