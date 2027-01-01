# BMW E36 / Z3 Temic ZAE2 airbag module: the manual BMW never wrote

Plain-language documentation of the **Temic ZAE2** airbag control module, BMW part
`65.77-8374798`, software 38. It is the module of the early BMW Z3 and of the E36,
without side airbags. The pages explain what the module does, so that an owner or an
independent mechanic can understand the warning lamp, read the faults, read a crash
record and judge a used spare.

[![Crash sum and limits for three simulated pulses](figures/crash-curves.svg)](docs/02-crash-detection.md#crash-curves)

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

## Start here

| You want to | Read |
|---|---|
| Know why the lamp is on, or buy a spare | [Quick guide](docs/01-overview.md#quick-guide) |
| Know if this fits your module | [Other modules](docs/01-overview.md#other-modules) |
| Know how far to trust a statement | [How this manual was made](docs/01-overview.md#how-this-manual-was-made) |

## The documentation

1. [Overview](docs/01-overview.md): the system, the lamp, the connector, spare modules
2. [Crash detection](docs/02-crash-detection.md): how the module decides to fire
3. [Settings and memory](docs/03-settings-memory.md): the coding, the EEPROM map, the crash record
4. [Diagnosis](docs/04-diagnosis.md): the commands, a worked example, every fault code
5. [Program](docs/05-program.md): the start, the self-test, the main loop

[`data/`](data/) holds the fault codes, the EEPROM map and the crash settings as CSV files.

## Tools

The tools in [`tools/`](tools/) work offline on memory files that you made from your
own module and put in [`dump/`](dump/). They hold no BMW code and no data.

| Tool | What it does |
|---|---|
| `scan.py` | Reads an EEPROM copy and prints identity, coding, faults and crash records in plain words |
| `emu11.py` | A small 68HC11 emulator. It runs routines of your own program copy |
| `crashsim.py` | Runs the crash calculation of your program copy on made-up acceleration curves |
| `sweep.py`, `charts.py` | Draw the two charts in `figures/` again |
| `make_sample.py` | Builds a made-up EEPROM copy, to try `scan.py` without a module. [Sample output](tools/sample-output.txt) |

No tool reads, writes or commands a module. [tools/README.md](tools/README.md) has the details.

## Which cars

The ZAE2 `8374798` has one airbag and one belt tensioner for each front seat. BMW
fitted it until 06/1999. Later Z3s have the `MRSZ3` and `MRSZ4` modules with a brown,
differently keyed socket. They are another system, and these pages do not cover them.

All facts come from **one module** in a European Z3 of model year 1998. "This car" in
the text is that car.

## Help wanted

- **Report your module.** Open an issue of the type *Report your module* with the output of `scan.py`. It holds no chassis number and no serial number.
- **A photo of an open ZAE2 board**, with the markings of the two accelerometers, would settle the size of one acceleration unit.
- The [open questions](docs/01-overview.md#not-known-yet) list the rest.

Do not post memory files, firmware or BMW documents in this repository.

## Licence

Code in `tools/`: MIT, see [LICENSE](LICENSE). Text, figures and data: CC-BY-4.0, see
[LICENSE-docs](LICENSE-docs).
