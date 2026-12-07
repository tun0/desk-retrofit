# desk — schematic as text

Generated from KiCad's own netlist export (`kicad-cli sch export netlist`)
against the current `desk.kicad_sch`, so this reflects actual
connectivity, not the Python source. Regenerate the raw connection list (and
diff it against a saved copy, or another variant) with:

```sh
cd schematics && python3 sch.py && python3 netlist_text.py desk.kicad_sch
```

This document adds functional descriptions on top of that raw list. Kept as
a reference for understanding the circuit or rebuilding it by hand — not a
substitute for `sch.py`, which is the actual source of truth.

## Components

| Ref | Value | Notes |
|---|---|---|
| PS1 | 29V 1.8A 52W (via motor housing) | wall supply, current-limiting |
| D8 | SB560 | reverse-polarity protection: series Schottky, A on `VIN` (TB5.1), K on `VSW`. Same part as D1/D7 |
| D4 | 36V bidir | TVS, input transient protection; no fuse fitted, see README 6.1 |
| C4 | 220u 63V low-ESR | input bulk cap; 63 V clears D4's clamp, low-ESR for the ramp ripple (README 5 item 14) |
| U5 | LM2576HVS-5.0 29V-5V | buck regulator, SMD (TO-263-5) - the true through-hole HV part wasn't sourceable, see README 6.5; real part is base symbol LM2596T-12, a pin-compatible non-HV placeholder for the library's own missing HV/SMD variant, see TODO.md |
| D7 | SB560 | buck catch diode: K on the switch node (U5.2), A on GND. Same part as D1 |
| L1 | 330u | buck inductor, switch node (U5.2) to +5V. Power inductor, not a colour-ring choke - see README 6 |
| C5 | 470u 10V | +5V output cap, low-ESR (LM2576 stability minimum is ~234u at 29 V in / 330u L1) |
| TB4 | motor pair | 2-position screw terminal; board-side termination for MOT_2/MOT_1, pigtails to J3 via J2 (no longer drawn - see Connectors) |
| TB5 | supply pair | 2-position screw terminal; board-side termination for VIN/GND (VIN → D8 → VSW), pigtails to J3 via J2 |
| TB1 | signal pair | 2-position screw terminal; board-side termination for HND_A/HND_B, pigtails to J4 via J1 |
| TB2 | power pair | 2-position screw terminal; board-side termination for +3V3/GND, pigtails to J4 via J1 |
| TB3 | ToF signal pair | 2-position screw terminal; SDA/GPIO38 and SCL/GPIO21 breakout, wired straight to U1 (pin order free) for a future VL53L1X (Phase 2, not started - see README 8). Fully routed and DRC-clean - originally targeted GPIO12/13, moved after those pins proved unroutable, see README 8.1. +3V3/GND for the same sensor are on TB6. |
| TB6 | ToF power pair | 2-position screw terminal; 1=+3V3, 2=GND for the future ToF sensor (board revision 2; replaces the earlier plan of a second wire under each of TB2's screws) |
| U1 | ESP32 | bare devkit, no display - see README 5/6; real part is Espressif's ESP32-S3-DevKitC symbol (vendored, see Controller section) as the closest local match |
| R3 | 4k7 | HND_A series resistor (rocker divider) |
| R5 | 100k | SW_A pull-up to +3V3 |
| R4 | 4k7 | HND_B series resistor (rocker divider) |
| R6 | 100k | SW_B pull-up to +3V3 |
| U2 | 74HCT123 | ~100 ms (R7/C1) monostable (retriggerable watchdog timer); HCT, not HC, so the 3V3 `KICK` is a valid high at a 5V supply. Library symbol is 74LS123 (same pinout) |
| R7 | 100k | U2 timing resistor |
| C1 | 2u2 | U2 timing capacitor |
| U3 | 74HCT08 | triple AND gate (3 of 4 gates used, the 4th has its inputs grounded); HCT for the same reason as U2. Library symbol is 74LS08 (same pinout) |
| C6 | 100n | U2 VCC decoupling, at pin 16 |
| C7 | 100n | U3 VCC decoupling, at pin 14 |
| R8 | 10k | DIR_A gate pulldown (boot-safe) |
| R9 | 10k | DIR_B gate pulldown (boot-safe) |
| R10 | 10k | PWM gate pulldown (boot-safe) |
| R12 | 100k | KICK pulldown, holds U2's trigger quiet while the ESP32 is in reset |
| Q1 | BC337 | gate driver for Q5, NPN half of a discrete push-pull (replaces a TC4427 IC) |
| Q2 | BC327 | gate driver for Q5, PNP half of the push-pull |
| R11 | 1k | Q1/Q2 base resistor |
| R13 | 10k | Q5 gate-source bleed |
| Q5 | IRLZ44N | main PWM FET, low side |
| D1 | SB560 | freewheel diode |
| K1 | SRD-05VDC-SL-C | energized: MOT_1 to MRET (raises the desk with the measured polarity, README 1.6; the mapping lives in `desk.yaml`); relay, real part Relay_SPDT (EN50005 pinout) |
| K2 | SRD-05VDC-SL-C | energized: MOT_2 to MRET (lowers it); relay, same part as K1 |
| D2 | flyback | K1 coil flyback diode |
| D3 | flyback | K2 coil flyback diode |
| Q3 | 2N7000 | K1 coil driver. Pinout is S-G-D (1/2/3), not G-D-S - see README 5 |
| Q4 | 2N7000 | K2 coil driver |
| U4 | ACS712ELCTR-05B | current sensor, in series with K1's leg; switched from ACS724xLCTR-05AB for real stock availability, checked pin-identical against both datasheets - see README 6.5/6.6. The library symbol used is literally named after this part now, no "extends" placeholder needed |
| R1 | 10k | ISENSE divider, top |
| R2 | 20k | ISENSE divider, bottom |
| C8 | 100n | ISENSE to GND at U1 pin 40: ADC sample-and-hold charge, and a second pole after C3 |
| SW1 | end stop | limit switch, in the leg |
| SW2 | end stop | limit switch, in the leg |
| D5 | bypass | SW1 bypass diode |
| D6 | bypass | SW2 bypass diode |
| M1 | 2R5 winding | motor |

## Power

Each rail is drawn as many separate flag symbols (one per tap point), not one
continuous wire — they still form a single real net each, because the
GND/rail symbols are flagged as Kicad power symbols (`(power global)`); see
`schlib.py`'s `Sym` docstring if adapting this pattern elsewhere. Confirmed
against Kicad's own netlist export, which merges them into one named net
each:

- **VIN**: TB5.1, J2.3, J3.3, PSU1.6, D8.2 — the supply as delivered, up to
  the reverse-polarity diode D8.
- **VSW**: D8.1, D4.1, C4.1, U5.1, D1.1, K1.12, K2.12 — the supply rail
  after D8: the input protection and buck input, and the
  motor side (the two relays' NC contacts and D1's cathode), all one net.
  An earlier version of this file described the input side as "a
  separate, unnamed net (same potential ...)". It was a separate net, and
  therefore not the same potential: nothing joined them. See README 5.
- **SW**: U5.2, D7.1, L1.1 — the buck's switch node. Not a supply rail.
- **+5V**: C5.1, L1.2, U5.4, D2.1, D3.1, K1.A2, K2.A2, Q1.1, R7.1, U1.21,
  U2.16, U2.3, U4.8, U3.14, C6.1, C7.1 — regulated 5V, after L1. U5's FB (pin 4)
  senses this side
- **+3V3**: R5.1, R6.1, TB2.1, TB6.1, U1.1, U1.2 — from the ESP32 board's own
  regulator (real part has two physical 3V3 pins, merged onto one net by
  Kicad's power-symbol matching even though only pin 1 is wired), not
  generated on this board; only fed out to the handset (via TB2/J1/J4) and
  the rocker pull-ups, and to TB6 for a future ToF sensor (README 8.1)
- **GND**: C4.2, C5.2, C1.1, D4.2, D7.2, PS1.2, Q5.3, Q3.1, Q4.1, Q2.1, R8.2,
  R9.2, R2.2, R10.2, TB5.2, TB2.2, TB6.2, U5.3, U5.5, U1.22, U1.23, U1.24, U1.44,
  U2.8, U2.14, U2.9, U2.10, U2.11, U3.12, U3.13, U4.5, U3.7, C6.2, C7.2

## Connectors

The board itself no longer carries a Mini-Fit Jr connector at all - see
"screw terminals" below. J3/J4 remain: both Molex Mini-Fit Jr, 4 circuit
dual row (README 1.5). Real part: Kicad's `Conn_02x02_Top_Bottom` -
row-major numbering (pins 1,2 = row 1; pins 3,4 = row 2), confirmed against
Molex's own 5557-series sales drawing (SD-5557-003).

- **J3** (in motor housing): the actual mating half for the motor housing
  cable. Wired directly to the LEG section's own motor leads and to PS1,
  not to a same-named-label match - see the note at the end of this
  document. Mates with a short pigtail off TB4/TB5 (see below), not with a
  second Mini-Fit drawn on this sheet.
- **J4** (in handset): the actual mating half for the handset cable, wired
  directly to SW3/SW4. Mates with a short pigtail off TB1/TB2.

## Screw terminals (board-side termination)

TB1, TB2, TB4, TB5 replace what used to be two board-side Mini-Fit Jr connectors
(J2, J1) - the board now only ever solders to a screw terminal (no crimp
tool needed for board assembly); a short crimped pigtail, off-board,
carries each circuit on from there to J3/J4's actual Mini-Fit pins. Real
part: Kicad's `Screw_Terminal_01x02`, 2-position, 2.54mm pitch.

- **TB4** (motor pair): 1=`MOT_1` (K1.11), 2=`MOT_2` (also U4.1, U4.2 -
  IP+, both leads). TB4's order is free (pigtail); J2/J3's is not:
  `MOT_n` is circuit n, which is Molex pin n. (Until revision 2 the nets
  were named by direction, `MOT_A` = circuit 2 / `MOT_B` = circuit 1, and
  the sheet had `MOT_A` on pin 1, contradicting its own polarity note.)
- **TB5** (supply pair): 1=`VIN` (→ D8 → `VSW`), 2=GND.
  Mirrored (pins face right, toward the SUPPLY chain) rather than left
  (toward TB4) - see `sch.py`.
- **TB1** (signal pair): 1=`HND_A` (also R3.2), 2=`HND_B` (also R4.2). No
  README-documented circuit numbering exists here (unlike TB4) - this
  assignment is for routing convenience only.
- **TB2** (power pair): 1=`+3V3`, 2=GND. Mirrored, same reasoning as TB5.

## Controller (U1 = ESP32)

Real part: Kicad's `ESP32-S3-DevKitC` (github.com/espressif/kicad-libraries,
CC-BY-SA 4.0 - vendored in `espressif.kicad_sym`, not part of the local Kicad
install). Bare devkit, no display - this hardware lives under the desk, not
somewhere a display is ever seen (README 5); a display, if ever added, would
be a separate on-desk peripheral. Chosen over `Arduino_Nano_ESP32` for its
bare GPIO-numbered pins, matching how this design already refers to every
signal (the Nano's exposed pins don't even overlap with the GPIOs this
design uses).

GPIO choice was picked for schematic-wiring simplicity, not final PCB
routing - expect this table to change once routing is considered. Only
constraints respected: avoid strapping (GPIO 0/3/45/46), avoid this specific
module's flash/PSRAM-reserved range (GPIO 22-37 - wider than the usual 26-32
since this is an N16R8/octal-PSRAM part), avoid native USB (GPIO 19/20), keep
ISENSE on an ADC1-capable pin (GPIO1-10; ADC2 and WiFi can coexist on the S3
unlike the classic ESP32, but ADC1 is still simpler).

| U1 pin | GPIO | Net | Goes to |
|---|---|---|---|
| 21 | (5V) | +5V | supply |
| 22 | (GND) | GND | ground (1 of 4 GND pins, only this one wired) |
| 1/2 | (3V3) | +3V3 | source for TB2/handset feed (2 physical pins, 1 wired, merged by Kicad's power matching) |
| 5 | GPIO5 | DIR_A | R8.1, U3.2 (gate A input) - was GPIO39 until board revision 2: MTCK's internal pull-up is on from reset and held DIR_A at ~0.6V against R8 |
| 38 | GPIO41 | DIR_B | R9.1, U3.5 (gate B input) - was GPIO40 until board revision 2: the ROM drives MTDO high in USB-OTG download boot |
| 39 | GPIO42 | PWM | R10.1, U3.10 (gate C input) |
| 12 | GPIO8 | MODE | unconnected (spare) |
| 4 | GPIO4 | KICK | U2.2 (monostable B, rising-edge trigger input), R12.1 |
| 40 | GPIO2 | ISENSE | R1.2, R2.1 (divider midpoint), C8.1 |
| 18 | GPIO12 | - | unconnected (spare) - was SDA, moved off this pin, see below |
| 19 | GPIO13 | - | unconnected (spare) - was SCL, moved off this pin, see below |
| 35 | GPIO38 | SDA | TB3.2 (ToF prep, Phase 2 not started), see README 8.1 |
| 27 | GPIO21 | SCL | TB3.1 (ToF prep, Phase 2 not started), see README 8.1 |
| 37 | GPIO40 | - | unconnected (spare) - was DIR_B until board revision 2; do not reuse for a drive line |
| 15 | GPIO9 | SW_A | R3.1, R5.2 |
| 16 | GPIO10 | SW_B | R4.1, R6.2 |

This table matches `sch.py`'s `SIGNAL_GPIO` and `desk.yaml`. An earlier
version listed GPIO17/18/21 and KICK on GPIO1, an assignment the schematic
had already moved away from. The other ~30 pins on this real part (GPIO4-7, most of the JTAG/UART
pins, etc.) are unconnected - normal for a full-featured real MCU symbol
where a given design only uses a fraction of the breakout, not a sign of
anything missing. `CHIP_PU` (pin 3, the board's own EN) is also left
unconnected - it has an onboard pull-up on real devkits, no external drive
needed.

Rocker dividers: `HND_A` → R3 (4k7) → node also pulled to +3V3 through R5
(100k) → `SW_A`. Same pattern for `HND_B`/R4/R6/`SW_B`. Dry contacts, no
clamp diodes (29V can never reach these conductors).

## Watchdog + gating (U2 = 74HCT123, U3 = 74HCT08)

- U2 pin 2 (B, rising-edge trigger) ← `KICK` (U1.4, GPIO4); R12 (100k) to GND
- U2 pin 1 (A) → GND, pin 3 (Clr) → +5V. Idle is A=L, B=L, so neither
  Clr rising with +5V at power-up nor KICK falling through R12 at an
  ESP32 reset can trigger it (both did with KICK on A; README §6.5)
- U2 pin 15 (RCext) ← R7 (100k) from +5V, and C1 (2u2) to GND; pin 14
  (Cext) → GND. So C1 sits across pins 14/15, as the datasheet requires.
  Pulse width is K·R·C with K ≈ 0.45 for TI/Nexperia HCT123 at 5V, about
  100ms. The control loop kicks at 200Hz, so that is ample margin
- U2's second monostable is unused: pins 9/10/11 (A/B/Clr) → GND
- U2 pin 13 (Q, watchdog output) → `WDOG` net → U3 pins 1, 4, 9 (the "A"
  input of each of the three AND gates)
- U2 pin 4 (~Q) — unconnected
- U2 pins 16/8 (VCC/GND) → +5V / GND

Each AND gate: `WDOG` AND `<signal>` → gated output to the corresponding FET.

| Gate | A (WDOG) | B (signal) | Y (out) | Pulldown | Drives |
|---|---|---|---|---|---|
| U3 unit 1 | pin 1 | pin 2 = DIR_A | pin 3 | R8 (10k) on pin 2 | Q3 gate |
| U3 unit 2 | pin 4 | pin 5 = DIR_B | pin 6 | R9 (10k) on pin 5 | Q4 gate |
| U3 unit 3 | pin 9 | pin 10 = PWM | pin 8 | R10 (10k) on pin 10 | R11 → Q1/Q2 base |

U3 pins 14/7 (VCC/GND, unit 5) → +5V / GND. Pulldowns hold each gated line
low (drive lines safe) before the MCU boots.

## Drive

- **Q1/Q2** (BC337/BC327, discrete push-pull gate driver - replaces a
  TC4427 driver IC, see README/APPENDIX for why): bases tied together ←
  U3 gate-3 output (pin 8) through R11 (1k); emitters tied together →
  **Q5.1** (gate), with R13 (10k) gate to GND. Q1 collector → +5V; Q2
  collector → GND.
- **Q5** (IRLZ44N, main PWM FET): gate ← Q1/Q2 emitters; source → GND;
  drain (`MRET`) → K1.14, K2.14, D1.2.
- **D1** (SB560, freewheel): A → `MRET`; K → `VSW`.
- **Q3** (2N7000): gate ← U3 unit-1 output (pin 3); drain → K1's coil
  (`A1`/D2 node); source → GND.
- **Q4** (2N7000): gate ← U3 unit-2 output (pin 6); drain → K2's coil
  (`A1`/D3 node); source → GND.
- **K1** (relay, UP): coil A2 → +5V, coil A1 → Q3 drain + D2 cathode (D2
  anode → +5V, flyback) - A1/A2's roles swapped from a pre-rotation
  layout (`sch.py`'s own history); the schematic is correct, this doc
  wasn't. Contacts: 12 (NC) → `VSW`; 14 (NO) → `MRET`; 11 (COM) → TB4
  pin 1 (`MOT_1`, pigtails on to the motor housing connector J3).
- **K2** (relay, DOWN): same pattern - coil via Q4/D3; 12 (NC) → `VSW`; 14
  (NO) → `MRET`; 11 (COM) → U4 pin 3 (IP-).
- **U4** (ACS712ELCTR-05B, current sensor): VCC (pin 8)/GND (pin 5) →
  +5V/GND. IP- (pin 3, both leads) ← K2.11. IP+ (pin 1, both
  leads) → TB4 pin 2 (`MOT_2`) — U4 sits in series in K2's leg only; K1's
  leg (`MOT_1`) bypasses it directly. (It was in K1's leg until board
  revision 2; moved to K2's because that removes two wire crossings.) Which of IP+/IP- faces which side
  is arbitrary (README 4.4 - either leg works, direction isn't used) and
  was picked for routing. VIOUT (pin 7) → R1.1. FILTER (pin 6) →
  C3 (47n) → GND: with the chip's internal ~1.7k that is a ~2 kHz pole
  (1n, ~80 kHz, until board revision 2). VCC is decoupled by C2 (100n).
- **R1/R2** (10k/20k): OUT → R1 → R2 → GND; the R1/R2 midpoint is `ISENSE`,
  fed to U1 pin 40 (GPIO2), with C8 (100n) from there to GND.

## Leg (unmodified motor housing internals)

- `MOT_1` → SW1.2 ∥ D5.1 (cathode) → common node (SW1.1, D5.2) → M1.1
- `MOT_2` → SW2.2 ∥ D6.1 (cathode) → common node (SW2.1, D6.2) → M1.2

Each end stop's bypass diode has its cathode on the connector side, so it
conducts only when that conductor is the negative one: the motor can always
drive away from a stop it is sitting on. The two pairs are symmetric, so the
sheet doesn't say which is the top and which the bottom stop (since board
revision 2; it used to say "top limit"/"allows down" and so on). Which is
which depends only on the measured polarity (README 1.6), which the board
never needs. The handset's two rockers are likewise both just "rocker".

This section is physically inside the motor housing/leg and reached only via
J3 (which pigtails on to TB4/TB5 on the board) — it's the same hardware as
the stock desk, unmodified.

**Previously found here, since fixed:** `MOT_2`/`MOT_1` used to be global
labels placed only in this section, far from the board-side connector, which
meant they never actually merged with that connector's own pins in Kicad's
netlist (global labels merge by matching text anywhere on the sheet, and
those pins carried no such label). Fixed by adding `J3` — the actual mating
half, wired straight to this section's motor leads instead of relying on
label-matching. See `sch.py`.
