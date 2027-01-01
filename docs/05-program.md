# Airbag program

The airbag module of the BMW Z3 runs 24 KB of firmware (the program in the module) in a Motorola 68HC11KA4. This page covers how that firmware is built: the start-up (boot), the main loop, the 1 ms task, and the inputs and outputs. The manual of the module is [Airbag module](01-overview.md).

| Item | Value |
|---|---|
| Firmware version | `ZAE2 v3.8`, software 38 |
| Firmware image | `airbag-8374798-20270101-174841.program.bin`, `A000`-`FFFF`, SHA-256 `a36cf9464406...` |
| Is the image good | Yes. The start-up check of the module, run on the image, gives the stored value `396F` |
| Clock | 4 MHz bus, 1 timer count = 1 microsecond, main tick 1 ms |
| K-line (the single diagnosis wire) | 9600 baud, 8 data bits, even parity |
| Code found | 21,505 of 24,512 bytes. Most of the rest is tables |

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

Nothing on this page was tested by sending a command to the car. The crash calculation, the firing choice, the fault classes and the crash signal were run in an emulator (a PC program that runs the firmware instruction by instruction).

## Memory map

| Range | What | Notes |
|---|---|---|
| `0000`-`02FF` | RAM, 768 bytes | The stack (scratch memory for return addresses) starts at `02FF` and grows down. A stack guard is checked every 1 ms |
| `1000`-`107F` | Registers of the 68HC11KA4 | ADC (analog-to-digital converter: voltage to number) results `1031`-`1034`. Serial port `1070`-`1077`. Clock monitor bit in `1039` |
| `0D80`-`0FFF` | EEPROM (memory that keeps its content without power), 640 bytes | Map in [EEPROM map](03-settings-memory.md#eeprom-map) on the Settings and memory page |
| `A000`-`FFFF` | Firmware, 24,576 bytes | `A000`: stored checksum (a sum that shows if data is intact) word `396F`. `A002`: reset (processor restart) entry. `FFC2`: version text `ZAE2   v3.8`. `FFD6`-`FFFF`: interrupt vectors |

RAM addresses `0002` to `0064` hold the unpacked crash parameter set; the crash-detection page lists each cell.

## Interrupt vectors

The vectors (the addresses the processor jumps to on an interrupt, which is an urgent event that pauses its work) are in the standard 68HC11 order. Eight vectors are in use: reset and clock monitor share one entry, five more do work, and the IRQ handler is empty. Every other vector points to a three-byte stub (a tiny jump instruction) that jumps to one common stop routine (`A7CF`), which resets the module.

| Vector | Source | Points to | Use |
|---|---|---|---|
| `FFD6` | Serial port (SCI) | `A73D` | Not described here |
| `FFDA` | Pulse accumulator edge, pin `1000.7` | `A741` | Supply-dip guard during start-up. It switches outputs off and measures an ADC channel until the pin is low again. Below 167 of 255 it forces a reset (`A7CF`). Switched off before the main loop starts (`A378`) |
| `FFE2` | Timer compare 4 | `A700` | The 1 ms tick of the start-up: ms clock `0120`, watchdog pulse on `1006.1`, one step of the EEPROM writer every 10 ms. At the end of start-up the tick moves to timer compare 1 (`A396`-`A3B8`) |
| `FFE6` | Timer compare 2 | `A4A1` | The task switch, once per ms. The 1 ms task arms it 40 microseconds ahead (150 with a crash trigger). It ends the diagnosis slice, swaps the stack pointer (`012B`, `012D`) back to the main loop and runs the second half of the 1 ms task: crash calculation, trigger check, stack guard |
| `FFE8` | Timer compare 1 | `A40E` | The 1 ms tick. It jumps through RAM pointer `0129`, which points to the 1 ms task `A413` in normal work |
| `FFF2` | IRQ pin | `A883`, then `A844` | Does nothing: it returns at once. The pin is likely unused |
| `FFFC` | Clock monitor | `A002` | The deliberate reset between the start-up stages |
| `FFFE` | Reset | `A002` | Power-on |
| All others (`FFD8`, `FFDC`-`FFE0`, `FFE4`, `FFEA`-`FFF0`, `FFF4`-`FFFA`) | SPI, pulse accumulator overflow, timer overflow, timer compare 3 and 5, input captures, RTI, XIRQ, SWI, illegal opcode, COP | Stubs in `A868`-`A88F` | Jump to `A7CF`: stop and reset |

Level: the table is read from the vector bytes and the code of each handler (certain). "In normal work `0129` points to `A413`" is likely.

## The parts of the program

Three tasks share one processor.

| Task | What it does | How often |
|---|---|---|
| Crash calculation | Reads the accelerometers (acceleration sensors) and judges the crash. It has priority over the other tasks | Every 1 ms |
| Main loop | Tests the wiring of each igniter (squib), the supply, the SRS warning lamp and the seat occupancy mat (SBE). Stores faults and counts the operating time | Every 500 ms |
| Diagnosis | Answers the tester (diagnosis tool) | In a slice of about 40 microseconds in each 1 ms |

The next table gives the steps in order of time.

| Step | What happens | Code |
|---|---|---|
| Start-up | Checks firmware, RAM and timer. Stops when one is bad | `A24E`, `BE38`, `BE4F`, `BE70` |
| Load | Copies the self-test job mask, the coding, the calibration and the crash parameter set from EEPROM to RAM | `D600`, `AD2C` |
| Self-test | Tests the clock, the accelerometers, the lamp, the supply and each fitted circuit. It runs in stages. The module resets itself between stages, and RAM word `0127` holds the next one. See [A stop during the start](#a-stop-during-the-start) | `E442`, `D7F7`, `D879`, `E542` |
| Normal | Every 1 ms: reads two accelerometer channels and runs the crash calculation. A 10-step table does the slow work | `A413`, `AEBA`, `A7E5` |
| Watch | Every 500 ms: tests the circuits, counts the operating time, updates faults | `A3C0`, `E740` |
| Crash | Changes to the fire routine, switches the circuits, stores a crash record | `A59B`, `E79F` |
| Power-off | Saves the operating counter | `A5C9`, `CFB3` |

The circuits are 0 driver bag, 1 driver belt tensioner (pretensioner), 2 passenger tensioner, 3 passenger bag.

## Stages of the start

Start-up runs in five stages with four resets between them. RAM word `0127` holds the next stage. The RAM keeps its content through each reset. Figure 1 shows the order.

```mermaid
flowchart TD
  A["Cold start, E4C1<br/>check firmware and RAM, load EEPROM blocks,<br/>wait for the supply, start clock test"]:::service --> B["Stage C95A, E0E9<br/>compare the clocks after the reset"]:::service
  B --> C["Stage 9CA5, E144<br/>judge the clock, test the circuits,<br/>zero point, prepare accelerometer 1"]:::service
  C --> D["Stage 36C5, D879<br/>judge accelerometer 1, prepare accelerometer 2"]:::service
  D --> E["Stage 635C, D879<br/>judge accelerometer 2, test outputs,<br/>lamp and circuits, E542"]:::service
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
| `36C5`, `635C` | Accelerometer self-test, accelerometer 1 and 2 |
| `47D6`, `25B9` | The same test again, accelerometer 1 and 2 |

### A stop during the start

The firmware resets itself on purpose. It sets bit 3 of register `1039` (the clock monitor) and then runs the `STOP` instruction. On a 68HC11 this causes a reset, and the clock monitor vector points to the same start address `A002` as a normal reset.

Stop reason bit 5 in `0FB7` is 0 on this car. A bit of 0 means that the stop happened. This one means that the accelerometer self-test waited more than 200 ms for input `1006.7`. The table says what follows from such a stop.

| Question | Answer | Level |
|---|---|---|
| What does the module do? | It writes the reason to `0FB7`, clears the stage, resets and starts from the beginning (`D9CB`, `A657`, `A7CF`) | Certain |
| Does it store a fault? | No. No code reads `0FB7`, and no fault code is raised. `FS_LESEN` shows nothing | Certain |
| Is the car protected meanwhile? | No. The crash calculation starts only after the whole start-up sequence | Certain |
| How often does it try? | Without limit. Nothing counts the tries | Certain |
| If the next try is good? | Normal operation. Only the bit in `0FB7` stays 0 | Certain |
| If every try fails? | The module never becomes ready and does not answer the tester | Certain |
| What does the driver see? | The lamp stays on until a start-up is complete (`E3B0`) | Likely |

The bit was already 0 in the dump (memory copy read from the module) of 2026-12-30. Its date and its cause are not known. The last saved self-test passed. A lamp that goes out after start-up means that start-up was complete.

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
  N -- "yes" --> V["Check for EEPROM write errors<br/>Test the supply<br/>F21D, self-test job 0C"]:::service
  V --> L{"Supply<br/>good?<br/>DB.5"}:::guard
  L -- "no" --> E
  L -- "yes" --> T["Test lamp, buckles,<br/>seat mat, child seat<br/>self-test jobs 15, 0E, 0F, 17"]:::service
  T --> G["For each fitted circuit, 3 to 0:<br/>line tests, self-test jobs 07 and 08<br/>igniter resistance, self-test job 01, if 08 is good<br/>E772"]:::service
  G --> E["Wait until 500 ms<br/>A3FA"]:::service
  E --> S
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
```

*Figure 2: The main loop, one pass in 500 ms*

The loop has no exit. A self-test job that is off in the [job mask](03-settings-memory.md#job-mask) is skipped.

## The 1 ms task

A timer interrupts the main loop every 1 ms. Figure 3 shows what happens then. During a crash the main loop stands still until the fire routine is done.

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
  Q -- "yes" --> F["Fire routine, calculation continues<br/>E79F, A50F"]:::service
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

The table lists what the firmware reads and switches. The pins of the connector are on [Airbag module](01-overview.md#connections).

| Register or bit | Direction | Meaning | Level |
|---|---|---|---|
| ADC `1031`, `1032` | In | Accelerometer 1 and 2 | Certain |
| ADC `1033`, `1034` | In | Measuring lines: supply, buckles, igniters. The output chip selects the source | Certain that they are shared |
| `1000.7` | In | High means supply too low (likely). Start-up waits while it is high. In normal work it is polled every 10 ms (`A5C9`): high for 20 ms saves the operating counter, high for about 150 ms stops the module | Use certain, meaning likely |
| `1006.6` | In | Needed by the tensioners, and by the airbag pulse count. Likely the safing sensor | Use certain, name likely |
| `1006.7` | In | The accelerometer self-test waits for it, up to 200 ms | Use certain, name unknown |
| `00B5.0` | In, through a chip | Seat mat signal | Certain |
| `1006.1` | Out | Goes low and high again in each 1 ms task. Likely the pulse for an outside watchdog (a circuit that resets a hung processor) | Likely |
| `B3`, `B4` | Out, through a chip | Airbags and tensioners | Certain |
| `B3.2` | Out, through a chip | Crash signal, 30 ms (`F411`) | Pulse certain, pin likely |
| `B7`, `B8` | Out, through a chip | Side airbags, not used | Certain |
| Chip register 2, bit 5 | Out | Warning lamp: 0 = on, 1 = off | Likely |

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Diagnosis](04-diagnosis.md) | [Contents](../README.md#the-documentation)
