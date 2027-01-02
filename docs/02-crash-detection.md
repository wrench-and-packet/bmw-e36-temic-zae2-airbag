# Airbag crash detection

The airbag module of the BMW Z3 reads two accelerometers (sensors that measure acceleration and deceleration) and turns them into one decision: fire or do not fire. This page covers the calculation, its delta-v integral (the crash sum: a running sum of acceleration), its thresholds (values that the integral must pass) and the whole crash parameter set (the 80 bytes that tune the calculation). The manual of the module is [Airbag module](01-overview.md).

Addresses and command numbers are hexadecimal. "Certain" means read from the code. "Likely" means inferred. `A7.2` is bit 2 of RAM byte `00A7`.

On this page: [In short](#in-short) | [Crash curves](#crash-curves) | [The calculation](#the-calculation) | [Crash settings](#crash-settings) | [Accelerometers](#accelerometers) | [Troubleshooting](#troubleshooting)

## In short

```mermaid
flowchart LR
  A["Accelerometer 1 and 2<br/>two samples per ms"]:::device --> B["Zero point, gain,<br/>limit 80 counts, dead band"]:::service
  B --> C["Delta-v integral per channel<br/>add new, take old out"]:::service
  C --> D["Larger integral"]:::service
  B --> E["How even, how long,<br/>how steady is it?"]:::service
  E --> F["Threshold for this ms"]:::service
  D --> G{"Integral above<br/>the threshold?"}:::guard
  F --> G
  G -- "minus 8" --> H["Level 1"]:::service
  G -- "threshold" --> I["Level 2"]:::service
  G -- "plus 4, 44 or 130" --> J["Level 3"]:::service
  classDef service fill:#dcfce7,stroke:#16a34a,color:#111827
  classDef data fill:#fef9c3,stroke:#ca8a04,color:#111827
  classDef device fill:#ffedd5,stroke:#ea580c,color:#111827
  classDef host fill:#dbeafe,stroke:#2563eb,color:#111827
  classDef guard fill:#fee2e2,stroke:#dc2626,color:#111827
  classDef person fill:#f3e8ff,stroke:#9333ea,color:#111827
```

*Figure 1: From acceleration to decision*

- **The threshold is not fixed.** It starts at 385 and drops to 154 when the delta-v integral builds up on both channels (one signal path per accelerometer).
- **Level 3 moves with time.** It is 4 above the threshold in the first 10 ms of hard deceleration. It is 44 above it up to 40 ms, and 130 later.
- **Both channels must be plausible (make sense together).** When they differ a lot, the threshold stays high.

## Crash curves

The curves come from the firmware (the program in the module) itself. An emulator (a PC program that runs the firmware instruction by instruction) runs the real crash calculation (`AEBA`) with the crash parameter set of this car, one step per ms. The pulses are made up: smooth, and the same on both channels. They are not measured crashes.

[![Crash sum and limits for three simulated pulses](../figures/crash-curves.svg)](../figures/crash-curves.svg)

*Figure 2: Three pulses, and how the crash sum climbs to the limits*

| Pulse | Peak, length | Largest integral | Belt tensioners (pretensioners) | US airbag level | European airbag level |
|---|---|---|---|---|---|
| Hard crash | 50 counts, 80 ms | 694 | 20 ms | 21 ms | 21 ms |
| Long soft crash | 20 counts, 120 ms | 222 | 53 ms | 55 ms | Not reached |
| Hard knock | 15 counts, 50 ms | 132 | Not reached | Not reached | Not reached |

The base threshold for the delta-v integral (crash sum in the figures) starts high and drops when the integral builds up on both channels. The European threshold rises with time: base plus 4, then plus 44, then plus 130.

Figure 3 shows what fires for 315 smooth pulses.

[![Map of pulse size and length against the level reached](../figures/crash-map.svg)](../figures/crash-map.svg)

*Figure 3: What this car fires, by size and length of the pulse*

- **The step from nothing to everything is narrow.** Most pulses that fire the tensioners also fire the airbags.
- **The `us` coding (equipment flag) changes little in a hard crash.** In smooth pulses it fires 0 to 12 ms earlier. It changes the result only near the threshold: in 9 of the 315 pulses the airbags fire with `us` and not with `ece`.
- **A short pulse needs a higher peak.** At 10 ms the airbags need a peak of 32 counts. At 30 ms they need 18.
- **Size of a count (one step of acceleration):** 20 counts is about 7 to 10 g on each channel. See [Accelerometers](#accelerometers).

The curves do not show three things:

- the input `1006.6`, which the tensioners also need (likely a mechanical safing sensor, a second check against a false fire)
- the real shape of a crash
- the time that the hardware needs to fire

The second sample in each ms is assumed to come 0.5 ms after the first.

| Check of the emulator | Result |
|---|---|
| Start-up (boot) check of the firmware, run in the emulator | Passes |
| Crash parameter set loaded and unpacked by the firmware, against the saved RAM | 144 of 144 cells equal |
| No input for 1 second | Integral stays 0, nothing is reported |
| Pulse from behind | Only the rear impact flag is set, nothing fires |

## The calculation

The firmware runs these steps every 1 ms.

| Step | What the firmware does | Address |
|---|---|---|
| 1. Read | Takes the mean of two samples per channel. Applies zero point and gain from the calibration, a limit of ±80 and a dead band (small values count as zero) | ADC (analog-to-digital converter) `1031`, `1032` |
| 2. Axes | Uses the sum and the difference of the two channels as two axes. The sum for `A8` is taken before the dead band | - |
| 3. Window | Adds the last N ms per channel. Keeps the larger and the smaller one | `0086`, `0088`. Larger `008A`, smaller `008C` |
| 4. Delta-v integral | Per channel: adds the new sample, takes the limited old sample out, adds the bias (a small correction, see below) | `0094`, `0096`. Larger `0098` |
| 5. Strength | Sorts the larger of the two mean accelerations (4 samples; 2 samples while `A4.0` is set) into a bin (a range class). The firmware does this before step 4 | `B3EB`-`B42C`, jump table `BE2A` |
| 6. Phase | Changes from 0 to 1 when the integral is above the threshold and the severity time `009F` has reached T1. Goes back to 0 when the integral is above the threshold with a severity time below T1, or when the crash is quiet (both windows within +-48). The firmware sets it in step 8 | `0069`, `BD8E`-`BDD5` |
| 7. Threshold | Sets the threshold for this ms | `0200`, `BCF5`-`BD44` |
| 8. Compare | Compares the larger integral with the threshold | - |

The accelerometers likely sit at an angle, left and right of the driving direction. Their sum is then the driving direction.

| Strength bin | 6 | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|
| Mean acceleration, counts | Below 0 | 0-5 | 6-11 | 12-17 | 18-23 | 24-31 | 32 and up |

### The limit

The base threshold is at offset 19-20 of the crash parameter set.

| Situation | Threshold |
|---|---|
| Normal | 2 x the base value |
| The fast path (a shortcut for high, equal channels) is active (`A2.6`) | 1 x |
| The channels are not clearly unequal, the integral is at least half the base value, and the smaller window is not too low (`A2.4`) | 1 x |
| The channels are clearly unequal (`A3.2`), `A2.4` is set and the smaller window is above 50 | 1 x |
| Phase 0, and the 24 ms sum is below offset 37 (`A4.1`) | Half the base value is added, also to the 1 x value |

In a normal crash pulse the 1 x value applies from an integral of 77 on. See [Crash curves](#crash-curves).

### The bias

The bias is a small value that the firmware adds to the integral in each ms. Three tables hold it.

| Table | Used when |
|---|---|
| A | The channels are equal (`A3.0`) |
| B | The channels are neither equal nor clearly unequal (`A3.1`) |
| C, added | The crash is steady. All three must be true: the change of acceleration is below 1, 2, 4, 8, 12, 16 (bins 0 to 5), the larger window is above offset 31, and `A8` is between offsets 37 and 38 |

| Exception | Bias |
|---|---|
| The change of acceleration is above 12, 12, 24, 32, 40 (bins 0 to 4) | None |
| The channels are clearly unequal (`A3.2`): the windows differ by offset 36 or more | Offset 6 or 7, not the tables |
| The recoil flag `A2.0` is set | None |
| Strength bin 6 (negative mean acceleration) | None |
| Bins 4 and 5, and the larger window is above offset 21 | None |
| Phase 0, positive value of A or B, bins 0 to 2 | 0 (`A4.0`, `A4.4`), a quarter (`A4.1`) or a half (`A4.2`) |
| Phase 0, positive value of A or B, `A8` below -100 (`B5B4`): in bins 3 to 5 always, in bins 0 to 2 only when no rule of the row above applies | 0 |

### The calculation as pseudocode

```
every 1 ms:                                # AEBA-BE27
    # p[n] = crash parameter at offset n, unpacked value
    # step numbers = the table above. Order = the firmware: 5 runs before 4
    # phase is set in step 8 (and reset in 4e), so a change made in step 8
    #   acts from the next ms on
    # >> n = shift right by n bits, rounds down
    # mean / 2 and / 4 also round down

    # 1. read and condition                             (AEBA-AF37)
    for each channel:
        raw = mean of 2 ADC samples        # one from this tick, one that the
                                           # routine took in the ms before
        raw = clamp(raw, 10, 245)
        a   = (raw - zero) * gain / 128    # rounded; zero, gain: calibration
        a   = clamp(a, -80, +80)
    -> a1, a2

    # 2. axes, before the dead band                     (AF3A-B008)
    axis_sum = a1 + a2
    if abs(axis_sum) > p[13]:
        A8 = clamp(A8 + axis_sum, -6000, +6000)         # longitudinal velocity
    else:
        A8 moves to 0 by p[14], stops at 0
    slow_avg = F >> 6                      # F = filter store, RAM 01F7
    F = F - slow_avg + axis_sum            # time constant 64 ms
    if abs(A8) > p[41]:
        AA = AA + (A8 >> 2), limited to 16 bits         # displacement
    else:
        AA moves to 0 by p[15], stops at 0

    # dead band, per channel, keeps the sign            (B037, B0A8)
    if abs(a) <= p[35]:  a = 0
    else:                a = sign(a) * (abs(a) - p[35] + p[35]/2)
    # all later steps use a1, a2 after the dead band

    # 3. windows and flags                              (B00B-B3E8)
    win1 = sum of the last p[3] samples of a1
    win2 = sum of the last p[3] samples of a2
    old1, old2 = the samples that just left these windows (p[3] ms old)
    win_hi = larger(win1, win2)
    win_lo = smaller(win1, win2)
    diff   = abs(win1 - win2)
    diff10 = sum of min(diff/4, 255) over the last 10 ms
    sum24  = sum of (a1 + a2) over the last 24 ms       # RAM 0090
    side24 = sum of (a1 - a2) over the last 24 ms       # RAM 0092

    A4.0 = sum24 < p[37] - p[18]
    A4.1 = sum24 < p[37]                                # "sum24 is low"
    A4.2 = sum24 < p[37] + p[17]           # so A4.1 always sets A4.2 too
    A4.3 = A8 >= p[37]
    A4.4 = A8 > p[38]                      # tested only when A4.3 is set
    A4.5 = A8 < -100                       # tested only when A4.3 is clear

    A2.1 = win_hi < 48 and win_lo > -48                 # quiet
    A2.4 = win_hi >= 0 and win_lo > low_limit  # low_limit: from the ms before
    A2.5 = win_hi < -80

    if A4.0:    # little deceleration in the last 24 ms
        mean_i   = mean of the last 2 samples of channel i
        change_i = abs(a_i - mean_i)
    else:
        mean_i   = mean of the last 4 samples of channel i
        change_i = abs(mean of the last 2 samples - mean_i)
    mean_hi = larger(mean_1, mean_2)
    mean_lo = smaller(mean_1, mean_2)
    change  = larger(change_1, change_2)

    # fast path
    if win_lo > p[25] and diff < p[26]:
        A2.6 = 1;  A2.7 = (mean_hi - mean_lo < p[34])
    else:
        A2.7 = 0
        A2.6 stays 1 only if it was 1 and A2.4 and win_hi >= p[25]
    low_limit     = -base if A2.6 else p[39]            # for the next ms
    unequal_limit = 5000  if A2.6 else p[36]            # for this ms

    # recoil flag
    if A2.5:
        if not A2.0 and mean_hi < p[62]:  A2.0 = 1, recoil_time = 0
    else if A2.0:
        recoil_time = recoil_time + 1
        if recoil_time == p[64]:  A2.0 = 0

    # 5. strength bin                                   (B3EB-B42C)
    bin = 6 if mean_hi < 0, else 0 (0-5), 1 (6-11), 2 (12-17),
          3 (18-23), 4 (24-31), 5 (32 and up)

    # channel state: exactly one of three flags         (B42F-B472)
    if diff < p[26]:
        state = equal if diff10 <= 100 else between
    else:
        state = clearly_unequal if diff >= unequal_limit else between
    if state == equal and diff10 > 50 and not A4.0 and not A4.4:
        state = between
    # A3.0 = equal, A3.1 = between, A3.2 = clearly unequal

    # 4. delta-v integral per channel
    # 4a. bias, normally the same value for both channels   (B475-BAEA)
    bias1 = bias2 = 0
    if A3.2:
        n = p[7] if A2.4 else p[6]
        if n != 0 and not (A2.4 and A2.6):
            for each channel i with a_i > 0:
                bias_i = -(a_i >> (abs(n) - 1))
    else if bin == 6:                      # no bias
        if mean_lo > -36:  bin = 0         # only opens the bleed in 4e
    else if A2.0:
        no bias
    else if change > (12, 12, 24, 32, 40)[bin] for bin 0..4:
        no bias
    else if bin in (4, 5) and win_hi > p[21]:
        no bias
    else:
        b = table A[bin][phase] if A3.0 else table B[bin][phase]
        if phase == 0 and b > 0:           # the first match wins
            if   bin <= 2 and (A4.4 or A4.0):  b = 0
            elif bin <= 2 and A4.1:            b = b / 4
            elif bin <= 2 and A4.2:            b = b / 2
            elif A4.5:                         b = 0
        if bin in (3, 4, 5) and A3.0 and A2.7 and phase == 0
                and integral >= win_hi:    # both from the ms before
            b = b + p[12]
        if change < (1, 2, 4, 8, 12, 16)[bin] and win_hi > p[31]
                and p[37] <= A8 <= p[38]:  # A4.3 set, A4.4 clear
            b = b + table C[bin][phase]
        bias1 = bias2 = b

    # 4b. limit the samples that leave                  (BAED-BB61)
    if old1 < p[62] and old2 < p[62]:
        old1 = old2 = 0                    # nothing is taken out
    else for each channel i:
        if old_i > p[8 + phase]:
            if phase == 1 or A4.1:  old_i = p[8 + phase]
        else if old_i < p[10 + phase] and not A2.6:
            old_i = p[10 + phase]

    # 4c. add up                                        (BB64-BB7F)
    int_i = int_i + a_i - old_i + bias_i

    # 4d. floor, 4e. bleed                              (BB92-BC6B)
    if A3.2:
        int_i = larger(int_i, -1000)       # and no bleed
    else if bin < bin_limit:               # RAM 009E: 2, or 4 (see 7b)
        for each channel i:
            if int_i < 0:
                int_i moves to 0 by 10 (by 5 when A2.5), stops at 0
            else if A2.1:                  # quiet
                phase = 0                  # the crash is over
                if not A2.0:
                    int_i moves towards win_i by
                        abs(int_i - win_i) >> (p[61, phase 0] - 1)
                    int_i = larger(int_i, 0)
            else if int_i - win_i > p[32 + phase]:
                int_i = int_i - ((int_i - win_i - p[32 + phase])
                                 >> (p[61, this phase] - 1))
                int_i = larger(int_i, 0)

    # 4f. the signs must fit                            (BC6E-BCAF)
    if win_i < 0 and int_i > 0:               int_i = 0
    if win_i > 0 and int_i < 0 and not A2.0:  int_i = 0

    integral = larger(int1, int2)                       # RAM 0098
    A7.7 = integral >= 125                              # algorithm wake-up

    # 6. severity time                                  (BCCF-BCF2)
    if win_hi > p[27] or integral > p[27]:
        if mean_hi >= 2:  sev_time = sev_time + 1       # else it holds
    else:
        sev_time = sev_time - 1, stops at 0

    # 7. threshold for this ms                          (BCF5-BD44)
    if A2.6:
        threshold = base
    else if A3.2:
        threshold = base if A2.4 and win_lo > 50 else 2 * base
    else:
        threshold = base if A2.4 and integral >= base/2 else 2 * base
    if phase == 0 and A4.1:
        threshold = threshold + base/2                  # also on the fast path

    # 7b. upper limit for the integral in phase 1       (BD47-BD77)
    if phase == 1 and win_hi > p[40] and integral > win_hi:
        integral = win_hi;  int1 = win1;  int2 = win2
        bin_limit = 4                      # next ms: bleed in bins 0-3
    else:
        bin_limit = 2

    # 8. compare, and set the phase                     (BD7A-BDEA)
    if integral + p[16] > threshold:       level 1 (A7.2, also sets A7.7)
    if integral > threshold:
        level 2 (A7.0)
        if   sev_time < p[4]:  phase = 0;  extra = p[28]
        elif sev_time < p[5]:  phase = 1;  extra = p[29]
        else:                  phase = 1;  extra = p[30]
        if integral > threshold + extra:   level 3 (A7.1)
    # when the integral is not above the threshold, phase stays as it is
    # A7.0 to A7.3 and A7.6 stay set. This routine never clears them

    # rear impact and side detection                    (BDED-BE24)
    if slow_avg < p[65]:    rear_timer = p[67]
    else if rear_timer > 0: rear_timer = rear_timer - 1
    if rear_timer > 0 and AA < p[23]:      A7.3, also A7.7
    if abs(side24) > p[42]:                A7.6, also A7.7
```

The pseudocode was read from the firmware. A PC program with the same logic was compared with the emulator, which runs the real routine (`AEBA`): 480 random double pulses, 131,211 ms, no difference. The code runs step 5 before step 4 and sets the phase in step 8, so the block follows that order. The names quiet, recoil and between are descriptions of what the flags do, not names from BMW.

## Crash settings

The crash parameter set has 80 bytes in EEPROM (memory that keeps its content without power). [Every crash setting](#every-crash-setting) names every byte. [How this car's set differs](#how-this-cars-set-differs) compares this car with the other BMW sets.

### How the stored bytes unpack

At start-up the firmware copies the 80 bytes to RAM `005C` and unpacks them to the working cells. The column "Car bytes" of the next table is the stored form, "Car" is the unpacked value.

| Offset | Stored as | Unpacked to |
|---|---|---|
| 3 to 24 | Bytes, and 16-bit words high byte first | Copied as they are to RAM `0002`-`0017` |
| 25 to 34 | One unsigned byte | A 16-bit word |
| 35 | One signed byte | A 16-bit word |
| 36 to 38 | One unsigned byte | Times 2, as a 16-bit word |
| 39 | One signed byte | Times 2, as a 16-bit word |
| 40 to 42 | One unsigned byte | Times 4, as a 16-bit word |
| 43 to 54 | Two signed nibbles (4-bit values, -8 to 7) | Each times 2. High nibble = phase 0, low nibble = phase 1 |
| 55 to 60 | Two signed nibbles | Each times 4. High nibble = phase 0, low nibble = phase 1 |
| 61 | Two unsigned nibbles | As they are. High nibble = phase 0, low nibble = phase 1 |
| 62-63 | Signed 16-bit word | As it is. `0000` becomes -8 |
| 64 | One unsigned byte | As it is. 0 becomes 50 |
| 65 to 67 | Bytes | Copied to RAM `01F9`-`01FB` |
| 0 to 2, 68 to 77 | - | Not unpacked |
| 78-79 | 16-bit word, high byte first | Checksum (a sum that shows if the data is intact): the sum of offsets 0 to 77 |

- Offset 43 `C0`: high nibble `C` = -4, times 2 = -8; low nibble 0 = 0.
- Offset 57 `50`: 5 times 4 = 20, and 0.
- Offset 40 `96` = 150, times 4 = 600.
- Offset 39 `E2` = -30, times 2 = -60.

These rules give 102 RAM cells (`0002`-`0064` and `01F9`-`01FB`), and all 102 equal the saved RAM of this car.

### Every crash setting

Value = after unpacking, decimal. E36 = BMW set e36_15ms. ROM = default at `F6D0`. Time in ms, the rest in the firmware's own units.

| Offset | EEPROM copy 1 / 2 | RAM | Car bytes | Car | E36 | ROM | Used at | Meaning | Level |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0E6A / 0EBA | - | 8C | 140 | 140 | 128 | skipped at AD56 | 8C = 140: matches the "140_xx" part of BMW's set names | label; likely |
| 1 | 0E6B / 0EBB | - | 01 | 1 | 1 | 0 | skipped AD57 | same in all BMW sets | unknown |
| 2 | 0E6C / 0EBC | - | 13 | 19 | 9 | 0 | skipped AD58 | set number (140_07 has 07, 140_16 has 10h) | label; likely |
| 3 | 0E6D / 0EBD | 0002 | 0D | 13 | 14 | 22 | B00E | length N of the sliding velocity-change window, in ms (one sample a ms) | certain |
| 4 | 0E6E / 0EBE | 0003 | 0A | 10 | 14 | 12 | BDA6 | time T1: while severity-time 9F < T1 the high threshold uses offset 28 and phase 0 | certain |
| 5 | 0E6F / 0EBF | 0004 | 28 | 40 | 40 | 38 | BDBC | time T2: between T1 and T2 offset 29 is used, later offset 30; phase 1 from T1 on | certain |
| 6 | 0E70 / 0EC0 | 0005 | FF | -1 | -2 | -2 | B4E7 B50E | unequal channels (A3.2), A2.4 clear: a positive sample is subtracted again after a right shift of abs(v)-1. 0 = off | certain |
| 7 | 0E71 / 0EC1 | 0006 | FE | -2 | -2 | -2 | B497 B4BE | same, A2.4 set | certain |
| 8 / 9 | 0E72 / 0EC2 | 0007 / 0008 | 0A 18 | 10 / 24 | 24 / 36 | 14 / 18 | BB0C BB1E BB3A BB4C (index = phase) | upper limit for the old sample that leaves the integral (phase 0 / 1; in phase 0 only when A4.1 is set) | certain |
| 10 / 11 | 0E74 / 0EC4 | 0009 / 000A | EE E4 | -18 / -28 | -24 / -36 | -12 / -16 | BB2B BB59 (index = phase) | lower limit for the old sample that leaves the integral (not when A2.6 is set) | certain |
| 12 | 0E76 / 0EC6 | 000B | 06 | 6 | 0 | 30 | B867 B96B BA66 | extra added per ms in bins 3, 4, 5 when both channels agree (A2.7), phase 0 and integral >= larger window | certain |
| 13 | 0E77 / 0EC7 | 000C | 0A | 10 | 7 | 7 | AF49 | longitudinal velocity A8 integrates only when abs(a1+a2) is above this | certain |
| 14 | 0E78 / 0EC8 | 000D | 0F | 15 | 5 | 5 | AF7A AF87 | otherwise A8 runs back to 0 by this much per ms | certain |
| 15 | 0E79 / 0EC9 | 000E | 64 | 100 | 50 | 50 | AFEF AFFC | displacement AA runs back to 0 by this much per ms | certain |
| 16 | 0E7A / 0ECA | 000F | 08 | 8 | 10 | 30 | BD7D | head start of the belt-tensioner level: level 1 = threshold minus this | certain |
| 17 | 0E7B / 0ECB | 0010 | 96 | 150 | 120 | 60 | B136 | A4.2 set when the 24 ms sum is below (offset 37 + this), so also whenever A4.1 is set | certain |
| 18 | 0E7C / 0ECC | 0011 | 32 | 50 | 60 | 60 | B124 | A4.0 set when the 24 ms sum is more than this below offset 37 | certain |
| 19-20 | 0E7D / 0ECD | 0012 | 00 9A | 154 | 200 | 240 | AE96 B39B BCF9 BD12 BD27 | MAIN THRESHOLD on the velocity-change integral. Stored derived values: 01F2 = 2x (used by default), 01F0 = x/2 | certain |
| 21-22 | 0E7F / 0ECF | 0014 | 00 C8 | 200 | 225 | 240 | B8FD B9F8 | bins 4 and 5: no bias when the larger channel window is above this | certain |
| 23-24 | 0E81 / 0ED1 | 0016 | CD 38 | -13000 | -12000 | -14000 | BE0B | rear impact: displacement AA below this (signed) | certain use; "rear" likely |
| 25 | 0E83 / 0ED3 | 0018 | 7E | 126 | 55 | 60 | B354 B388 | fast path A2.6: BOTH channel windows above this and equal within offset 26; then the threshold is offset 19-20 without doubling. Once set it holds while A2.4 is set and the larger window is at or above this | certain |
| 26 | 0E84 / 0ED4 | 001A | 23 | 35 | 80 | 70 | B333 | channels count as equal (A3.0) when abs(window1 - window2) is below this | certain |
| 27 | 0E85 / 0ED5 | 001C | 28 | 40 | 46 | 60 | BCCF | severity-time 9F counts up 1 per ms while the larger window or the integral is above this and the mean acceleration is >= 2 (below 2 it holds); it counts down to 0 while both are at or below this | certain |
| 28 | 0E86 / 0ED6 | 001E | 04 | 4 | 5 | 10 | BDB4 | high threshold = threshold + this (9F < T1) | certain |
| 29 | 0E87 / 0ED7 | 0020 | 2C | 44 | 50 | 40 | BDCA | high threshold = threshold + this (T1 <= 9F < T2) | certain |
| 30 | 0E88 / 0ED8 | 0022 | 82 | 130 | 120 | 180 | BDDB | high threshold = threshold + this (9F >= T2) | certain |
| 31 | 0E89 / 0ED9 | 0024 | 32 | 50 | 55 | 50 | B61C B6F5 B7CE B8C9 B9CD BAC8 | bias table C acts only when the larger channel window is above this | certain |
| 32 / 33 | 0E8A / 0EDA | 0026 / 0028 | 8C 78 | 140 / 120 | 100 / 100 | 120 / 160 | BC4C BC52 (index 2 x phase) | bins 0 and 1 (0-3 while 9E = 4; bin 6 counts as bin 0 when the smaller mean is above -36): part of (integral - window) above this is bled off | certain |
| 34 | 0E8C / 0EDC | 002A | 02 | 2 | 0 | 4 | B367 | channels agree (A2.7) when their mean accelerations (4 samples; 2 while A4.0 is set) differ less than this; tested only on the fast path | certain |
| 35 | 0E8D / 0EDD | 002C | 03 | 3 | 4 | 6 | B03C B046 B0AD B0B7 AEA7 | dead band per channel: abs(a) <= this counts as 0; above it the result is abs(a) - this + this/2 (half in 0065) | certain |
| 36 | 0E8E / 0EDE | 002E | 64 | 200 | 200 | 140 | B3AF | channels clearly unequal (A3.2) when abs(window1 - window2) reaches this (5000 on the fast path) | certain |
| 37 | 0E8F / 0EDF | 0030 | 4B | 150 | 100 | 200 | B11C B133 B143 | reference for the 24 ms sum (A4.1 below it) and for A8 (A4.3 at or above it) | certain |
| 38 | 0E90 / 0EE0 | 0032 | F0 | 480 | 510 | 500 | B14C | A8 above this sets A4.4: bias tables C off, A and B to 0 in bins 0-2 | certain |
| 39 | 0E91 / 0EE1 | 0034 | E2 | -60 | -60 | -60 | B3A9 | A2.4 set when the smaller channel window is above this (fast path: minus the main threshold) | certain |
| 40 | 0E92 / 0EE2 | 0036 | 96 | 600 | 272 | 272 | BD53 | phase 1: when the larger window is above this and the integral is above that window, both integrals are pulled down to their windows | certain |
| 41 | 0E93 / 0EE3 | 0038 | 17 | 92 | 160 | 160 | AFB5 AFBD | displacement AA integrates A8/4 only when abs(A8) is above this | certain |
| 42 | 0E94 / 0EE4 | 003A | 6E | 440 | 260 | 440 | BE1E | side detection: abs(sum of a1-a2 over 24 ms) above this sets A7.6 and the wake-up bit A7.7; no code reads A7.6 itself | certain |
| 43 | 0E95 / 0EE5 | 003C / 003D | C0 | -8 / 0 | -4 / 4 | -12 / 0 | B622 B633 | bias table C, acceleration bin 0, phase 0 / 1 | certain |
| 44 | 0E96 / 0EE6 | 003E / 003F | C3 | -8 / 6 | -6 / 4 | -12 / 0 | B6FB B70C | bias table C, acceleration bin 1, phase 0 / 1 | certain |
| 45 | 0E97 / 0EE7 | 0040 / 0041 | 03 | 0 / 6 | 4 / 4 | -8 / 0 | B7D4 B7E5 | bias table C, acceleration bin 2, phase 0 / 1 | certain |
| 46 | 0E98 / 0EE8 | 0042 / 0043 | C2 | -8 / 4 | 0 / 0 | -6 / 0 | B8CF B8E0 | bias table C, acceleration bin 3, phase 0 / 1 | certain |
| 47 | 0E99 / 0EE9 | 0044 / 0045 | 00 | 0 / 0 | -2 / 0 | -6 / 0 | B589 B5BE | bias table A, acceleration bin 0, phase 0 / 1 | certain |
| 48 | 0E9A / 0EEA | 0046 / 0047 | 22 | 4 / 4 | 4 / 4 | 12 / 8 | B662 B697 | bias table A, acceleration bin 1, phase 0 / 1 | certain |
| 49 | 0E9B / 0EEB | 0048 / 0049 | 12 | 2 / 4 | 4 / 4 | 12 / 8 | B73B B770 | bias table A, acceleration bin 2, phase 0 / 1 | certain |
| 50 | 0E9C / 0EEC | 004A / 004B | 20 | 4 / 0 | 6 / 8 | 0 / 0 | B814 B849 | bias table A, acceleration bin 3, phase 0 / 1 | certain |
| 51 | 0E9D / 0EED | 004C / 004D | F0 | -2 / 0 | 0 / 2 | 2 / 4 | B5D0 B605 | bias table B, acceleration bin 0, phase 0 / 1 | certain |
| 52 | 0E9E / 0EEE | 004E / 004F | F1 | -2 / 2 | 4 / 4 | 8 / 4 | B6A9 B6DE | bias table B, acceleration bin 1, phase 0 / 1 | certain |
| 53 | 0E9F / 0EEF | 0050 / 0051 | 20 | 4 / 0 | 2 / 14 | 8 / 8 | B782 B7B7 | bias table B, acceleration bin 2, phase 0 / 1 | certain |
| 54 | 0EA0 / 0EF0 | 0052 / 0053 | 00 | 0 / 0 | 0 / 8 | 8 / 8 | B87D B8B2 | bias table B, acceleration bin 3, phase 0 / 1 | certain |
| 55 | 0EA1 / 0EF1 | 0054 / 0055 | 00 | 0 / 0 | 8 / -4 | 0 / 0 | B9D3 B9E4 | bias table C, acceleration bin 4, phase 0 / 1 | certain |
| 56 | 0EA2 / 0EF2 | 0056 / 0057 | 00 | 0 / 0 | 8 / -4 | 0 / 0 | BACE BADF | bias table C, acceleration bin 5, phase 0 / 1 | certain |
| 57 | 0EA3 / 0EF3 | 0058 / 0059 | 50 | 20 / 0 | 0 / 0 | 0 / 0 | B918 B94D | bias table A, acceleration bin 4, phase 0 / 1 | certain |
| 58 | 0EA4 / 0EF4 | 005A / 005B | 40 | 16 / 0 | 0 / 0 | 0 / 0 | BA13 BA48 | bias table A, acceleration bin 5, phase 0 / 1 | certain |
| 59 | 0EA5 / 0EF5 | 005C / 005D | 00 | 0 / 0 | 4 / 8 | 0 / 8 | B981 B9B6 | bias table B, acceleration bin 4, phase 0 / 1 | certain |
| 60 | 0EA6 / 0EF6 | 005E / 005F | 00 | 0 / 0 | 8 / 12 | 0 / 8 | BA7C BAB1 | bias table B, acceleration bin 5, phase 0 / 1 | certain |
| 61 | 0EA7 / 0EF7 | 0060 / 0061 | 22 | 2 / 2 | 2 / 2 | 2 / 2 | BC01 BC3D | bleed speed, phase 0 / 1: shift right by (v-1), so 2 = half per ms | certain |
| 62-63 | 0EA8 / 0EF8 | 0062 | FF FA | -6 | -20 | -6 | AE66 BAED B3C9 | if both leaving old samples are below this nothing is taken out of the integral; a mean below it, while the larger window is below -80, also sets recoil flag A2.0. 0000 is replaced by -8 | certain |
| 64 | 0EAA / 0EFA | 0064 | 3C | 60 | 90 | 90 | AE74 B3E3 | time in ms until recoil flag A2.0 is cleared, counted only while the larger window is at or above -80. 0 is replaced by 50 | certain |
| 65-66 | 0EAB / 0EFB | 01F9 | FF F7 | -9 | -9 | 0 | BDF0 | rear impact: slow average of a1+a2 (filter constant 64 ms) below this starts the timer | certain use; "rear" likely |
| 67 | 0EAD / 0EFD | 01FB | 50 | 80 | 80 | 0 | BE00 | rear impact: timer in ms in which the displacement test (offset 23-24) is allowed | certain |
| 68-77 | 0EAE / 0EFE | - | 00 x10 | 0 | 0 | 0 | only in the checksum | not used; 0 in all sets | certain |
| 78-79 | 0EB8 / 0F08 | 00AA | 18 A6 | 18A6 | 16B3 | 16C8 | AD4B | checksum: 16-bit sum of offsets 0-77 | certain |

Not in the parameters, fixed in code: 24 ms sum length, limits +-80 and +-6000, algorithm wake-up at 125, bin limits, pulse times.
Rear impact (`A7.3`) fires nothing in this version: it makes a crash record (a stored log of the event) with `AA` in byte 7 (`E8E5`, `EB9C`) and sends the crash signal (`F411`). Side detection (`A7.6`) has no reader, but the same instruction sets the wake-up bit `A7.7`. The car's offset 23-24 is active (-13000); set 140_04 has -32768, which the comparison can almost never reach.

### How this car's set differs

BMW's file has other sets for near models. The table compares the main values. "-" means: see the full table above.

| Setting | This car | `e36_15ms` | ROM default |
|---|---|---|---|
| Base threshold | 154 | 200 | 240 |
| Time T1 | 10 | 14 | 12 |
| Window, ms | 13 | 14 | 22 |
| Fast-path threshold | 126 | 55 | 60 |
| Channels must agree within, on the fast path | 35 | 80 | 70 |
| Velocity decay | 15 | 5 | - |
| Displacement decay | 100 | 50 | - |
| Tensioner head start | 8 | 10 | 30 |
| Level 3 above the threshold | 4, 44, 130 | 5, 50, 120 | 10, 40, 180 |
| Bias tables | Own | Other | - |
| Recoil time | 60 | 90 | 90 |
| Rear impact | On | On | Off (timer 0) |

- **`140_04`**, BMW's other near set, differs only in offset 2, in offsets 23-24 (rear impact off) and in the checksum.
- **`140_00`** differs from the ROM default only in offsets 0, 1, 65-67 and the checksum.

## Accelerometers

The type of the accelerometers is not known. The firmware and the saved RAM give the values in the first table. Voltages assume that the accelerometer connects directly to the ADC with a 5 V supply.

| Item | Value | Level |
|---|---|---|
| ADC | 8 bits, 1 count = 19.5 mV. One acceleration count is about 1 ADC count | Certain from the code; voltage assumed |
| Zero point | ADC count 128 = 2.5 V, half the supply | Certain |
| Range used | 80 counts each way = 1.56 V | Certain |
| Self-test limits | 105.5 and 103, each plus and minus 30%. In ADC counts: a quarter of that | Certain. Likely the factory reading of each accelerometer |
| Last self-test of this car | 28.4 and 28.3 ADC counts = 0.55 V. Passed | Certain from the RAM of 2027-01-01 |
| Shape of the self-test | The raised value is read after bits `B6.2` and `B6.3` are cleared. 50 ms later the output is 3 to 4 ADC counts below its first value | Certain. That these bits drive the self-test is likely |

The shape does not look like a steady self-test output, so the self-test value cannot prove a type. The second table compares parts of that time.

| Part | Scale | Zero | Self-test change | Fit |
|---|---|---|---|---|
| Analog Devices ADXL150, ADXL250 | 38 mV/g | 2.5 V | 0.25 to 0.60 V | Possible |
| Analog Devices ADXL76, ADXL276, 38 mV/g | 38 mV/g | 2.5 V | 0.285 to 0.57 V | Possible. Made for airbags |
| Analog Devices ADXL76, ADXL276, 55 mV/g | 55 mV/g | 2.5 V | 0.413 to 0.825 V, typical 0.55 V | Possible, nearest value. Made for airbags |
| Motorola MMAS40G | 40 mV/g | 2.5 V | 20 to 30 g, about 1.0 V | Less likely. Data sheet not read, values from a search result (TBC) |
| Analog Devices ADXL50 | 19 mV/g | 1.8 V | -1.0 V | Does not fit. Values from a search result (TBC) |

The possible parts give this scale. It is an estimate until the part is read from the board.

| If the scale is | 1 count | Range used | 1 count for 1 ms |
|---|---|---|---|
| 38 mV/g | 0.51 g | 41 g | 0.018 km/h |
| 55 mV/g | 0.36 g | 28 g | 0.013 km/h |

The thresholds are not speeds of the car. The firmware adds bias values, ignores small values and measures at an angle to the driving direction.

A second estimate of the scale comes from the fire limit. In the emulator the smallest half sine-squared pulse of 100 ms that reaches level 3 has a peak of 18.4 counts and an area of 922 count-ms per channel. The table turns that into a speed change of the car. Published limits for front airbags are near 20 to 30 km/h against a fixed barrier (25 km/h in two owner's manuals for the USA; not a BMW value).

| Scale of the part | Sensor axis | 1 count along the car | Speed change at the level 3 limit | Fit |
|---|---|---|---|---|
| 55 mV/g | Along the car | 0.36 g | 12 km/h | Too low: a parking bump would fire |
| 38 mV/g | Along the car | 0.51 g | 17 km/h | Possible |
| 55 mV/g | 45 degrees | 0.51 g | 16 km/h | Possible |
| 38 mV/g | 45 degrees | 0.72 g | 24 km/h | Nearest |

So 0.51 to 0.72 g per count along the car is the likely band, and 0.36 g is unlikely. It is an estimate: the real pulse of a car has another shape. The tool `scan.py -rebuild` uses this band.

| Pulse length | Smallest peak for level 1 / 2 / 3, counts | Area at level 3, count-ms |
|---|---|---|
| 60 ms | 16.0 / 16.3 / 17.2 | 516 |
| 80 ms | 16.7 / 17.2 / 17.8 | 713 |
| 100 ms | 17.8 / 18.0 / 18.4 | 922 |
| 120 ms | 18.6 / 19.1 / 19.5 | 1171 |
| 150 ms | 19.2 / 19.8 / 23.4 | 1753 |

The limit is nearly a peak value (16 to 20 counts), not a fixed speed change.

### The board of the later module

No photo of an open `ZAE2` was found. A [photo of the later Temic module `MRSZ3`](https://www.ecufile.net/ecu-file-description/TEMIC-MRSZ3-BMW-E36-Z3-65.77-6908896-EEPROM/20722/), BMW 6908896, listed for the E36 and Z3, shows its board. It is another module, so the table is only a clue for this one.

| Seen on the `MRSZ3` board | What it suggests for the `ZAE2` |
|---|---|
| Two metal cans, both marked `BAX50` (the first letter can also be an 8) | Two accelerometers of one type. The 50 can mean a range of 50 g (TBC) |
| The cans stand at about 45 degrees, left and right of the board axis | Fits the calculation, which uses the sum and the difference of the two channels |
| A long part with a bar code, 6146726903 | Can be the mechanical safing sensor (TBC) |

No data sheet for `BAX50` was found.

## Troubleshooting

See [Airbag module](01-overview.md#troubleshooting).

---

Previous: [Overview](01-overview.md) | [Contents](../README.md#the-documentation) | Next: [Settings and memory](03-settings-memory.md)
