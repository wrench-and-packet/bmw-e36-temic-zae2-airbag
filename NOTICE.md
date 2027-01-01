# Notice

This project documents the Temic ZAE2 airbag control module of the BMW Z3 and E36
for **repair, diagnosis and interoperability** with independently owned vehicles.
It describes how the module behaves, in the authors' own words.

## Licences

| Part | Licence | File |
|---|---|---|
| Code in `tools/` | MIT | [LICENSE](LICENSE) |
| Text in `docs/`, `README.md` and this file, the figures in `figures/`, the tables in `data/` | CC-BY-4.0 | [LICENSE-docs](LICENSE-docs) |

## What is here and what is not

| Here | Not here |
|---|---|
| Descriptions of the program, with addresses as signposts for someone who has read their own module | The program itself: no binary image, no memory file, no disassembly listing |
| Single values from the studied module, in tables: the crash settings, the calibration, the coding | The chassis number, the serial numbers and the lot code of the studied module. They are masked with `x` |
| What each diagnosis command does | The handler addresses of the commands, and how the factory mode is used |
| Tools that read and run **your own** memory files, offline | Any tool that reads, writes or commands a module. Any BMW data file. BMW's German fault texts |

The crash settings of other BMW sets that the tables compare come from BMW's coding
data. They are single values, given for comparison.

## Trademarks

"BMW", "Z3", model names and part numbers belong to BMW AG. They are used only to
name the part that the research concerns. This project is not affiliated with,
authorised by or supported by BMW AG or Temic.

## No warranty, and a safety system

The analysis comes from one privately owned module. What is marked *likely* or
*(TBC)* is a best conclusion, not a fact from BMW, and can be wrong. Nothing here
replaces a working airbag system that a competent technician has fitted and coded.
Everything is provided as it is, without warranty of any kind. The authors are not
liable for any claim, damage or injury that follows from its use.
