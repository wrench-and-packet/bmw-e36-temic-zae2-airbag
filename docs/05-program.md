# Airbag program

The airbag module of the BMW Z3 runs a 24 KB program in a Motorola 68HC11KA4. This page covers how that program is built: the start, the loop, the 1 ms task, and the inputs and outputs. The manual of the module is [Airbag module](01-overview.md).

| Item | Value |
|---|---|
| Program version | `ZAE2 v3.8`, software 38 |
| Program file | `airbag-8374798-20270101-174841.program.bin`, `A000`-`FFFF`, SHA-256 `a36cf9464406...` |
| Is the file good | Yes. The start-up check of the module, run on the file, gives the stored value `396F` |
| Clock | 4 MHz bus, 1 timer count = 1 microsecond, main tick 1 ms |
| Diagnosis line | 9600 baud, 8 data bits, even parity |
| Code found | 21,505 of 24,512 bytes. Most of the rest is tables |

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

Nothing on this page was tested by sending a command to the car. The crash calculation, the firing choice, the fault classes and the crash signal were run in an emulator.

## The parts of the program

Three jobs share one processor.

| Job | What it does | How often |
|---|---|---|
| Crash calculation | Reads the accelerometers and judges the crash. It has priority over the other jobs | Every 1 ms |
| Main loop | Tests the wiring of each igniter, the supply, the lamp and the seat mat. Stores faults and counts the operating time | Every 500 ms |
| Diagnosis | Answers the diagnosis tool | In a slice of about 40 microseconds in each 1 ms |

The next table gives the steps in order of time.

| Step | What happens | Code |
|---|---|---|
| Start | Checks program, RAM and timer. Stops when one is bad | `A24E`, `BE38`, `BE4F`, `BE70` |
| Load | Copies settings and calibration from EEPROM to RAM | `D600`, `AD2C` |
| Self-test | Tests the clock, the accelerometers, the lamp, the supply and each fitted circuit. It runs in stages. The module restarts itself between stages, and RAM word `0127` holds the next one. See [A stop during the start](#a-stop-during-the-start) | `E442`, `D7F7`, `D879`, `E542` |
| Normal | Every 1 ms: reads two accelerometer channels and runs the crash calculation. A 10-step table does the slow work | `A413`, `AEBA`, `A7E5` |
| Watch | Every 500 ms: tests the circuits, counts the operating time, updates faults | `A3C0`, `E740` |
| Crash | Changes to the fire program, switches the circuits, stores a crash record | `A59B`, `E79F` |
| Power-off | Saves the operating counter | `A5C9`, `CFB3` |

The circuits are 0 driver bag, 1 driver tensioner, 2 passenger tensioner, 3 passenger bag.

## Stages of the start

The start runs in five stages with four restarts between them. RAM word `0127` holds the next stage. The memory survives each restart. Figure 1 shows the order.

```mermaid
flowchart TD
  A["Cold start, E4C1<br/>check program and RAM, load settings,<br/>wait for the supply, start clock test"]:::service --> B["Stage C95A, E0E9<br/>compare the clocks after the restart"]:::service
  B --> C["Stage 9CA5, E144<br/>judge the clock, test the circuits,<br/>zero point, prepare sensor 1"]:::service
  C --> D["Stage 36C5, D879<br/>judge sensor 1, prepare sensor 2"]:::service
  D --> E["Stage 635C, D879<br/>judge sensor 2, test outputs,<br/>lamp and circuits, E542"]:::service
  E --> G{"All basic<br/>tests good?"}:::guard
  G -- "yes" --> F["Lamp off, 1 ms task on,<br/>main loop"]:::service
  G -- "no" --> X["No firing<br/>012F = 72"]:::guard
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
  classDef person fill:#f3e8ff,stroke:#9333ea,color:#111827
```

*Figure 1: The stages of the start*

| Value in `0127` | Stage |
|---|---|
| Any other value | Cold start |
| `C95A`, `9CA5` | Clock and timer test |
| `36C5`, `635C` | Accelerometer self-test, sensor 1 and 2 |
| `47D6`, `25B9` | The same test again, sensor 1 and 2 |

### A stop during the start

The program restarts itself on purpose. It sets bit 3 of register `1039` (the clock monitor) and then runs the `STOP` instruction. On a 68HC11 this causes a reset, and the clock monitor vector points to the same start address `A002` as a normal reset.

Stop reason bit 5 in `0FB7` is 0 on this car. A bit of 0 means that the stop happened. This one means that the accelerometer self-test waited more than 200 ms for input `1006.7`. The table says what follows from such a stop.

| Question | Answer | Level |
|---|---|---|
| What does the module do? | It writes the reason to `0FB7`, clears the stage and restarts from the beginning (`D9CB`, `A657`, `A7CF`) | Certain |
| Does it store a fault? | No. No code reads `0FB7`, and no fault code is raised. `FS_LESEN` shows nothing | Certain |
| Is the car protected meanwhile? | No. The crash calculation starts only after the whole start sequence | Certain |
| How often does it try? | Without limit. Nothing counts the tries | Certain |
| If the next try is good? | Normal operation. Only the bit in `0FB7` stays 0 | Certain |
| If every try fails? | The module never becomes ready and does not answer the diagnosis tool | Certain |
| What does the driver see? | The warning lamp stays on until a start is complete (`E3B0`) | Likely |

The bit was already 0 in the copy of 2026-12-30. Its date and its cause are not known. The last saved self-test passed. A lamp that goes out after the start means that the start was complete.

## Main loop

Figure 2 shows one pass of the main loop. All times count from the start of the pass.

```mermaid
flowchart TD
  S["Start of pass, time 0<br/>A3C0"]:::service --> P["Ask the EEPROM writer to pause<br/>F07D"]:::service
  P --> W{"Writer idle<br/>within 150 ms?"}:::guard
  W -- "yes" --> C["Count seconds, every second pass<br/>Update the lamp<br/>CF4B"]:::service
  C --> F["Update the fault memory<br/>skipped when B0.0 is set<br/>C96C"]:::service
  F --> R["Release the EEPROM writer<br/>wait until 250 ms<br/>F08F"]:::service
  W -- "no" --> R
  R --> N{"Firing<br/>allowed?<br/>012F"}:::guard
  N -- "no" --> E
  N -- "yes" --> V["Check for EEPROM write errors<br/>Test the supply<br/>F21D, job 0C"]:::service
  V --> L{"Supply<br/>good?<br/>DB.5"}:::guard
  L -- "no" --> E
  L -- "yes" --> T["Test lamp, buckles,<br/>seat mat, child seat<br/>jobs 15, 0E, 0F, 17"]:::service
  T --> G["For each fitted circuit, 3 to 0:<br/>line tests, jobs 07 and 08<br/>igniter resistance, job 01, if 08 is good<br/>E772"]:::service
  G --> E["Wait until 500 ms<br/>A3FA"]:::service
  E --> S
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
```

*Figure 2: The main loop, one pass in 500 ms*

The loop has no exit. A job that is off in the [job mask](03-settings-memory.md#job-mask) is skipped.

## The 1 ms task

A timer interrupts the main loop every 1 ms. Figure 3 shows what happens then. During a crash the main loop stands still until the fire program is done.

```mermaid
flowchart TD
  T["Timer, every 1 ms<br/>A413"]:::service --> A["Read both accelerometers"]:::service
  A --> B["Do one step of a ten-step table:<br/>supply, inputs, seat mat, EEPROM writer<br/>A7E5"]:::service
  B --> D["Diagnosis runs for about 40 microseconds<br/>C870"]:::service
  D --> C["Crash calculation<br/>AEBA"]:::service
  C --> Q{"Crash started and<br/>firing allowed?<br/>A7, 012F"}:::guard
  Q -- "no" --> K{"Stack guard<br/>good?<br/>A4EA"}:::guard
  K -- "yes" --> M["Main loop continues"]:::service
  K -- "no" --> X["Store the reason and stop<br/>A657"]:::service
  Q -- "yes" --> F["Fire program, calculation continues<br/>E79F, A50F"]:::service
  F --> R[("Crash record")]:::data
  R --> M
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
```

*Figure 3: The 1 ms task, which interrupts the main loop*

The crash check is also made before the diagnosis slice. Figure 3 shows it once. A 1 ms task that runs too long is only noted, as bit 1 of the stop reasons in `0FB7`. It does not stop the module.

## Inputs and outputs

The table lists what the program reads and switches. The pins of the connector are on [Airbag module](01-overview.md#connections).

| Register or bit | Direction | Meaning | Level |
|---|---|---|---|
| Converter `1031`, `1032` | In | Accelerometer 1 and 2 | Certain |
| Converter `1033`, `1034` | In | Measuring lines: supply, buckles, igniters. The output chip selects the source | Certain that they are shared |
| `1000.7` | In | Supply or energy reserve is good. The start waits for it | Likely |
| `1006.6` | In | Needed by the tensioners, and by the airbag pulse count. Likely the safing sensor | Use certain, name likely |
| `1006.7` | In | The accelerometer self-test waits for it, up to 200 ms | Use certain, name unknown |
| `00B5.0` | In, through a chip | Seat mat signal | Certain |
| `1006.1` | Out | Goes low and high again in each 1 ms task. Likely the pulse for an outside watchdog | Likely |
| `B3`, `B4` | Out, through a chip | Airbags and tensioners | Certain |
| `B3.2` | Out, through a chip | Crash signal, 30 ms (`F411`) | Pulse certain, pin likely |
| `B7`, `B8` | Out, through a chip | Side airbags, not used | Certain |
| Chip register 2, bit 5 | Out | Warning lamp: 0 = on, 1 = off | Likely |

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Diagnosis](04-diagnosis.md) | [Contents](../README.md#the-documentation)
