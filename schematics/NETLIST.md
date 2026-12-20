# desk — schematic as text

Generated from KiCad's own netlist export (`kicad-cli sch export netlist`)
against the current `desk.kicad_sch`, so this reflects actual
connectivity, not the Python source. Regenerate the raw connection list (and
diff it against a saved copy, or another variant) with:

```sh
cd schematics/gen && make && python3 netlist_text.py ../desk.kicad_sch
```

This document adds functional descriptions on top of that raw list. Kept as
a reference for understanding the circuit or rebuilding it by hand — not a
substitute for `gen/sch.py`, which is the actual source of truth.

## Components

| Ref | Value | Notes |
|---|---|---|
| PSU1 | 29V 1.8A 52W (via motor housing) | wall supply; the label's 1.8 A is not a limit, it holds 29 V at 3.5 A (README 2.4) |
| D8 | SB560 | reverse-polarity protection: series Schottky, A on `VIN` (TB5.1), K on `VSW`. Same part as D1/D7 |
| D4 | P6KE36CA | TVS (36V bidirectional), input transient protection; no fuse fitted, see README 6.1 |
| D9 | P6KE6.8CA | TVS across +5V: clamps 29V reaching the rail (U5 bridge, shorted switch or open FB) until it fails short, README 6.5 |
| C4 | 220u 63V low-ESR | input bulk cap; 63 V clears D4's clamp, low-ESR for the motor PWM's ripple: ~1.75 A rms through a loaded ramp and ~2.5 A rms at the current cap against a 0.88 A rating, for seconds at most, so a heating limit it does not reach (README 7.2) |
| U5 | LM2576HVS-5.0 29V-5V | buck regulator, SMD (TO-263-5) - the true through-hole HV part wasn't sourceable, see README 6.5; real part is base symbol LM2596T-12, a pin-compatible non-HV placeholder for the library's own missing HV/SMD variant, see `gen/symbols.py` |
| D7 | SB560 | buck catch diode: K on the switch node (U5.2), A on GND. Same part as D1 |
| L1 | 330u | buck inductor, switch node (U5.2) to +5V. Power inductor, not a colour-ring choke - see README 6 |
| C5 | 470u 35V | +5V output cap (Samwha `RD1V477M10016BB`, 10×16mm, general-purpose; LM2576 stability minimum is ~234u at 29 V in / 330u L1) |
| TB4 | motor pair | 2-position screw terminal; board-side termination for MOT_2/MOT_1, pigtails to J3 via J2 (no longer drawn - see Connectors) |
| TB5 | supply pair | 2-position screw terminal; board-side termination for VIN/GND (VIN → D8 → VSW), pigtails to J3 via J2 |
| TB1 | signal pair | 2-position screw terminal; board-side termination for HND_A/HND_B, pigtails to J4 via J1 |
| TB2 | power pair | 2-position screw terminal; board-side termination for +3V3/GND, pigtails to J4 via J1 |
| TB3 | ToF signal pair | 2-position screw terminal; SDA/GPIO38 and SCL/GPIO21 breakout, wired straight to U1 (pin order free) for a future VL53L1X (Phase 2, not started - see README 8). +3V3/GND for the same sensor are on TB6. |
| TB6 | ToF power pair | 2-position screw terminal; 1=+3V3, 2=GND for the future ToF sensor |
| U1 | ESP32 | bare devkit, no display - see README 5/6; real part is Espressif's ESP32-S3-DevKitC symbol (vendored, see Controller section) as the closest local match |
| R3 | 1k | HND_A to SW_A series resistor, protects GPIO9 |
| R5 | 5k1 | HND_A pull-up to +3V3; passes ~0.65 mA through a pressed rocker, reads low up to ~1.4 kΩ of contact resistance (README 4.3) |
| R4 | 1k | HND_B to SW_B series resistor, protects GPIO10 |
| R6 | 5k1 | HND_B pull-up to +3V3 |
| U2 | 74HCT123 | ~100 ms (R7/C1) monostable (retriggerable watchdog timer); HCT, not HC, so the 3V3 `KICK` is a valid high at a 5V supply. Library symbol is 74LS123 (same pinout) |
| R7 | 100k | U2 timing resistor |
| C1 | 2u2 | U2 timing capacitor |
| C2 | 100n | U4 VCC decoupling |
| C3 | 47n | U4 FILTER: ~2 kHz with the chip's internal ~1.7k |
| D10 | BAT85 | U2 RCext to +5V: discharges C1 into the rail, not U2, when +5V collapses (README 4.5) |
| U3 | 74HCT08 | quad AND gate (3 used, the 4th has its inputs grounded); HCT for the same reason as U2. Library symbol is 74LS08 (same pinout) |
| C6 | 100n | U2 VCC decoupling, at pin 16 |
| C7 | 100n | U3 VCC decoupling, at pin 14 |
| C9 | 100n | Q1 collector decoupling: Q5's gate-charge pulse returns locally |
| R8 | 10k | DIR_A gate pulldown (boot-safe) |
| R9 | 10k | DIR_B gate pulldown (boot-safe) |
| R10 | 10k | PWM gate pulldown (boot-safe) |
| R12 | 100k | KICK pulldown, holds U2's trigger quiet while the ESP32 is in reset |
| R14–R17 | 1k | series resistors GPIO → KICK / DIR_A / DIR_B / PWM: limit current through U2/U3's input clamps when the devkit runs on USB with this board unpowered |
| R18 | 100k | WDOG pulldown: U2 missing or pin 13 open leaves U3's watchdog inputs low, not floating |
| R19, R20 | 100k | Q3/Q4 gate pulldowns: U3 missing leaves the relay drivers off |
| R21 | 10R | Q5 series gate resistor, damps the emitter follower driving the gate |
| Q1 | BC337 | gate driver for Q5, NPN half of a discrete push-pull |
| Q2 | BC327 | gate driver for Q5, PNP half of the push-pull |
| R11 | 1k | Q1/Q2 base resistor |
| R13 | 10k | Q5 gate-source bleed |
| Q5 | IRLZ44N | main PWM FET, low side; local footprint with 1.5mm-wide pads (1.04mm gate to drain) |
| D1 | SB560 | freewheel diode |
| C10 | 1u 100V | VSW to GND ceramic between Q5's source and D1's cathode: closes the PWM's fast-edge loop locally (README 6.5) |
| K1 | SRD-05VDC-SL-C | energized: MOT_1 to MRET (raises the desk with the measured polarity, README 1.6; the mapping lives in `desk.yaml`); relay, real part Relay_SPDT (EN50005 pinout) |
| K2 | SRD-05VDC-SL-C | energized: MOT_2 to MRET (lowers it); relay, same part as K1 |
| D2 | 1N4148 | K1 coil flyback diode |
| D3 | 1N4148 | K2 coil flyback diode |
| Q3 | 2N7000 | K1 coil driver. Pinout is S-G-D (1/2/3), not G-D-S - see README 5 |
| Q4 | 2N7000 | K2 coil driver |
| U4 | ACS712ELCTR-20A-T | current sensor, in series with K2's leg, SOIC-8 soldered straight onto the board - see README 6.5/6.6 |
| R1 | 10k | ISENSE divider, top |
| R2 | 20k | ISENSE divider, bottom |
| C8 | 100n | ISENSE to GND at U1 pin 40: ADC sample-and-hold charge, and a second pole after C3 |
| SW1 | end stop | limit switch, in the leg |
| SW2 | end stop | limit switch, in the leg |
| D5 | bypass | SW1 bypass diode |
| D6 | bypass | SW2 bypass diode |
| M1 | 2R5 winding | motor |
| R24 | 0R link | wire link between the buck's output (5V_BUCK) and +5V; lift it to prove U5 alone or feed +5V from a bench supply |

Insurance footprints, so a later finding is a solder job rather than a
new board (README 6.5). All unpopulated (DNP) except the VSENSE divider:

| Ref | Value | Function |
|---|---|---|
| R22 | 100k | VSENSE divider, top, from VSW (fitted) |
| R23 | 10k | VSENSE divider, bottom; VSW / 11 into GPIO7 (ADC1) (fitted) |
| C11 | 100n | VSENSE filter (fitted) |
| R25 | 4k7 | SDA pull-up to +3V3, for a ToF module whose own are too weak |
| R26 | 4k7 | SCL pull-up to +3V3 |
| C12 | 10n 100V | across MOT_1/MOT_2 at TB4, for motor EMI or relay arcing; 10n at most (Q5 charges it every PWM cycle) |
| R27 | 10k | WDOG readback divider, top, from WDOG; never without R28 |
| R28 | 20k | WDOG readback divider, bottom; WDOG × 2/3 into GPIO6 |
| J5 | spare GPIO | 1x9 header: GPIO1, GPIO8, GPIO11–14, +3V3, GND, +5V |

## Power

Each rail is drawn as many separate flag symbols (one per tap point), not one
continuous wire — they still form a single real net each, because the
GND/rail symbols are flagged as Kicad power symbols (`(power global)`); see
`schlib.py`'s `Sym` docstring if adapting this pattern elsewhere. Confirmed
against Kicad's own netlist export, which merges them into one named net
each:

- **VIN**: TB5.1, J2.3, J3.3, PSU1.6, D8.2 — the supply as delivered, up to
  the reverse-polarity diode D8.
- **VSW**: D8.1, D4.1, C4.1, C10.1, U5.1, D1.1, K1.12, K2.12, R22.1 — the supply rail
  after D8: the input protection and buck input, and the
  motor side (the two relays' NC contacts and D1's cathode), all one net.
- **SW**: U5.2, D7.1, L1.1 — the buck's switch node. Not a supply rail.
- **5V_BUCK**: C5.1, D9.1, L1.2, R24.2, U5.4 — the buck's own output, after
  L1. U5's FB (pin 4) senses this side.
- **+5V**: C2.1, C6.1, C7.1, C9.1, D2.1, D3.1, D10.1, K1.A2, K2.A2, Q1.1,
  J5.9, R7.1, R24.1, U1.21, U2.16, U2.3, U3.14, U4.8 — regulated 5V, through the
  R24 link from 5V_BUCK
- **+3V3**: R5.1, R6.1, R25.1, R26.1, J5.7, TB2.1, TB6.1, U1.1, U1.2 (plus J1.3, J4.3, SW3.1,
  SW4.1 off-board, along the handset cable) — from the ESP32 board's own
  regulator (two physical 3V3 pins, joined on the devkit itself; pin 1
  gets no copper here, keeping it off the antenna; the footprint's jumper
  pad group ties it to pin 2), not
  generated on this board; only fed out to the handset (via TB2/J1/J4) and
  the rocker pull-ups, and to TB6 for a future ToF sensor (README 8.1)
- **GND**: C1.1, C2.2, C3.2, C4.2, C5.2, C6.2, C7.2, C8.2, C9.2, C10.2, D4.2,
  C11.2, D7.2, D9.2, J5.8,
  Q2.1, Q3.1, Q4.1, Q5.3, R2.2, R8.2, R9.2, R10.2, R12.2, R13.2, R18.2,
  R19.2, R20.2, R23.2, R28.2, TB2.2, TB5.2, TB6.2, U1.22, U1.23, U1.24, U1.44, U2.1,
  U2.6, U2.8, U2.9, U2.10, U2.11, U2.14, U3.7, U3.12, U3.13, U4.5, U5.3,
  U5.5 (plus PSU1.3, J1–J4 pin 4,
  SW3.3, SW4.3 off-board)

## Connectors

The board itself no longer carries a Mini-Fit Jr connector at all - see
"screw terminals" below. J3/J4 remain: both Molex Mini-Fit Jr, 4 circuit
dual row (README 1.5). Real part: Kicad's `Conn_02x02_Top_Bottom` -
row-major numbering (pins 1,2 = row 1; pins 3,4 = row 2), confirmed against
Molex's own 5557-series sales drawing (SD-5557-003).

- **J3** (in motor housing): the actual mating half for the motor housing
  cable. Wired directly to the LEG section's own motor leads and to PSU1.
  Mates with a short pigtail off TB4/TB5 (see below), not with a
  second Mini-Fit drawn on this sheet.
- **J4** (in handset): the actual mating half for the handset cable, wired
  directly to SW3/SW4. Mates with a short pigtail off TB1/TB2.

## Screw terminals (board-side termination)

The board solders only to screw terminals (no crimp tool needed for board
assembly); a short crimped pigtail, off-board, carries each circuit on to
J3/J4's Mini-Fit pins. J1/J2 in the schematic are the plugs on those
pigtails. Real
part: Kicad's `Screw_Terminal_01x02`, 2-position, 2.54mm pitch.

- **TB4** (motor pair): 1=`MOT_2` (U4.1, U4.2 - IP+, both leads; C12.2),
  2=`MOT_1` (K1.11; C12.1); silkscreen "M2 M1". TB4's order is free (pigtail,
  wired by the label); J2/J3's is not:
  `MOT_n` is circuit n, which is Molex pin n.
- **TB5** (supply pair): 1=`VIN` (→ D8 → `VSW`), 2=GND.
  Mirrored (pins face right, toward the SUPPLY chain) rather than left
  (toward TB4) - see `sch.py`.
- **TB1** (signal pair): 1=`HND_A` (also R3.2, R5.2), 2=`HND_B` (also R4.2, R6.2). No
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

GPIO constraints: avoid strapping (GPIO 0/3/45/46), avoid this specific
module's flash/PSRAM-reserved range (GPIO 26-37 - wider than the usual 26-32
since this is an N16R8/octal-PSRAM part; GPIO 22-25 don't exist on the S3), avoid native USB (GPIO 19/20), keep
ISENSE on ADC1 (GPIO1-10; CLAUDE.md invariant 5), and keep the drive lines
off pins the chip pulls or drives before firmware runs (GPIO39/MTCK has a
reset pull-up, GPIO40/MTDO is driven high in USB download boot).

| U1 pin | GPIO | Net | Goes to |
|---|---|---|---|
| 21 | (5V) | +5V | supply |
| 22/23/24 | (GND) | GND | ground |
| 44 | (GND) | GND | joined to 22 on the devkit; no copper here, keeps it off the antenna (README §6.5) |
| 2 | (3V3) | +3V3 | source for TB2/handset feed |
| 1 | (3V3) | +3V3 | joined to 2 on the devkit; no copper here, keeps it off the antenna (README §6.5) |
| 5 | GPIO5 | /DIR_A_IO | R15 → `DIR_A`: R8.1, U3.2 (gate A input) |
| 38 | GPIO41 | /DIR_B_IO | R16 → `DIR_B`: R9.1, U3.5 (gate B input) |
| 39 | GPIO42 | /PWM_IO | R17 → `PWM`: R10.1, U3.10 (gate C input) |
| 12 | GPIO8 | GPIO8 | J5.2 (spare) |
| 41 | GPIO1 | GPIO1 | J5.1 (spare, ADC1) |
| 6 | GPIO6 | WDOG_RB | R27.2, R28.1 (WDOG × 2/3, watchdog readback) |
| 7 | GPIO7 | VSENSE | R22.2, R23.1, C11.1 (VSW / 11, ADC1) |
| 17 | GPIO11 | GPIO11 | J5.3 (spare) |
| 20 | GPIO14 | GPIO14 | J5.6 (spare) |
| 4 | GPIO4 | /KICK_IO | R14 → `KICK`: U2.2 (monostable B, rising-edge trigger input), R12.1 |
| 40 | GPIO2 | ISENSE | R1.2, R2.1 (divider midpoint), C8.1 |
| 18 | GPIO12 | GPIO12 | J5.4 (spare) |
| 19 | GPIO13 | GPIO13 | J5.5 (spare) |
| 35 | GPIO38 | SDA | TB3.2, R25.2 (ToF prep, Phase 2 not started), see README 8.1 |
| 27 | GPIO21 | SCL | TB3.1, R26.2 (ToF prep, Phase 2 not started), see README 8.1 |
| 37 | GPIO40 | - | unconnected; not for a drive line (MTDO, driven high in USB download boot) |
| 15 | GPIO9 | SW_A | R3.1 |
| 16 | GPIO10 | SW_B | R4.1 |

This table matches `sch.py`'s `SIGNAL_GPIO` and `desk.yaml`. The other ~30 pins on this real part (most of the JTAG/UART
pins, etc.) are unconnected - normal for a full-featured real MCU symbol
where a given design only uses a fraction of the breakout, not a sign of
anything missing. `CHIP_PU` (pin 3, the board's own EN) is also left
unconnected - it has an onboard pull-up on real devkits, no external drive
needed.

Rocker inputs: `HND_A`, pulled to +3V3 through R5 (5k1), → R3 (1k) →
`SW_A`. Same pattern for `HND_B`/R6/R4/`SW_B`. Dry contacts, no
clamp diodes (29V can never reach these conductors).

## Watchdog + gating (U2 = 74HCT123, U3 = 74HCT08)

- U2 pin 2 (B, rising-edge trigger) ← `KICK` (U1.4, GPIO4); R12 (100k) to GND
- U2 pin 1 (A) → GND, pin 3 (Clr) → +5V. Idle is A=L, B=L, so KICK
  falling through R12 at an ESP32 reset cannot trigger it, nor can Clr
  rising with +5V while KICK is low; Clr rising while KICK is high can
  (README §4.5)
- U2 pin 15 (RCext) ← R7 (100k) from +5V, D10 (BAT85, K to +5V) and C1
  (2u2) to GND; pin 14
  (Cext) → GND. So C1 sits across pins 14/15, as the datasheet requires.
  Pulse width is K·R·C with K ≈ 0.45 for TI/Nexperia HCT123 at 5V, about
  100ms. The control loop toggles KICK every 5 ms tick, a rising edge
  (one kick) every 10 ms; U2's retrigger time eats into that margin
  (TODO.md, scope U2's Q)
- U2's second monostable is unused: pins 9/10/11 (A/B/Clr) → GND
- U2 pin 13 (Q, watchdog output) → `WDOG` net → U3 pins 1, 4, 9 (the "A"
  input of each of the three AND gates); R18 (100k) to GND; R27.1 (readback
  divider, DNP)
- U2 pin 6 (unused half's Cext) → GND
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

- **Q1/Q2** (BC337/BC327, discrete push-pull gate driver, see
  README/APPENDIX for why discrete): bases tied together ←
  U3 gate-3 output (pin 8) through R11 (1k); emitters tied together →
  R21 (10R) → **Q5.1** (gate), with R13 (10k) gate to GND. Q1 collector → +5V; Q2
  collector → GND.
- **Q5** (IRLZ44N, main PWM FET): gate ← R21 ← Q1/Q2 emitters; source → GND;
  drain (`MRET`) → K1.14, K2.14, D1.2.
- **D1** (SB560, freewheel): A → `MRET`; K → `VSW`.
- **Q3** (2N7000): gate ← U3 unit-1 output (pin 3), R19 (100k) to GND;
  drain → K1's coil (`A1`/D2 node); source → GND.
- **Q4** (2N7000): gate ← U3 unit-2 output (pin 6), R20 (100k) to GND;
  drain → K2's coil (`A1`/D3 node); source → GND.
- **K1** (relay, UP): coil A2 → +5V, coil A1 → Q3 drain + D2 anode (D2
  cathode → +5V, flyback). Contacts: 12 (NC) → `VSW`; 14 (NO) → `MRET`; 11 (COM) → TB4
  pin 2 (`MOT_1`, pigtails on to the motor housing connector J3).
- **K2** (relay, DOWN): same pattern - coil via Q4/D3; 12 (NC) → `VSW`; 14
  (NO) → `MRET`; 11 (COM) → U4 pin 3 (IP-).
- **U4** (ACS712ELCTR-20A-T, current sensor): VCC (pin 8)/GND (pin 5) →
  +5V/GND. IP- (pins 3/4) ← K2.11 (net `K2_COM`). IP+ (pins 1/2) → TB4 pin 1 (`MOT_2`) — U4 sits in series in K2's leg only; K1's
  leg (`MOT_1`) bypasses it directly. Which of IP+/IP- faces which side
  is arbitrary (README 4.4 - either leg works, direction isn't used) and
  was picked for routing. VIOUT (pin 7) → R1.1. FILTER (pin 6) →
  C3 (47n) → GND: with the chip's internal ~1.7k that is a ~2 kHz pole.
  VCC is decoupled by C2 (100n).
- **R1/R2** (10k/20k): OUT → R1 → R2 → GND; the R1/R2 midpoint is `ISENSE`,
  fed to U1 pin 40 (GPIO2), with C8 (100n) from there to GND.

## Leg (unmodified motor housing internals)

- `MOT_1` → SW1.2 ∥ D5.1 (cathode) → common node (SW1.1, D5.2) → M1.1
- `MOT_2` → SW2.2 ∥ D6.1 (cathode) → common node (SW2.1, D6.2) → M1.2

Each end stop's bypass diode has its cathode on the connector side, so it
conducts only when that conductor is the negative one: the motor can always
drive away from a stop it is sitting on. The two pairs are symmetric, so the
sheet doesn't say which is the top and which the bottom stop. Which is
which depends only on the measured polarity (README 1.6), which the board
never needs. The handset's two rockers are likewise both just "rocker".

This section is physically inside the motor housing/leg and reached only via
J3 (which pigtails on to TB4/TB5 on the board) — it's the same hardware as
the stock desk, unmodified.
