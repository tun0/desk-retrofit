# Independent schematic review: brief

The question to answer: **how likely is a board built exactly to this
schematic to work as specified below, on first power-up?** Give a
probability with your reasoning, then the defects behind it.

## What you may read

Only these files (paths relative to the repository root):

- `schematics/desk.kicad_sch`: the schematic (KiCad, symbols embedded)
- `schematics/desk.pdf`: the same, rendered
- `my_components/desk/desk_cover.cpp`, `desk_cover.h`, `desk.yaml`: the
  firmware that drives the board and its configuration (pins, PWM
  frequency). Read these from the branch where the current firmware
  lives, not the working tree:
  `git show claude/cover-firmware-fixes:my_components/desk/desk_cover.cpp`
  (same for `desk_cover.h` and `desk.yaml`). That `git show` is the only
  git command you may run.

Do **not** read anything else in the repository: no README, APPENDIX,
TODO, NETLIST.md, generator sources under `schematics/gen/`, or git
history. They hold the designer's own reasoning and would bias you
towards it. Look up manufacturer datasheets and pinouts on the web as
needed; that is expected.

## What the board is for

An in-line drive box for an electric standing desk. It sits between the
desk's existing power supply, its motor and its handset, and gives an
ESP32-S3 (ESPHome firmware) soft start/stop control of the motor.

Measured on the desk itself:

- Supply: 29.0 V DC, 1.8 A, current-limiting. That current limit is the
  desk's only collision protection; it is not to be replaced.
- Motor: one brushed DC motor, 2.5 Ω winding, direction set by polarity.
- End stops: passive limit switches in the leg, each bypassed by a diode
  so the motor can still drive away from an end stop.
- Handset: two rocker switches, read as dry contacts.

## Required behaviour ("works")

1. Runs from the 29 V supply; the ESP32-S3 devkit is powered from the
   board's own 5 V.
2. Direction is set by two SPDT relays. Both relays off connects both
   motor terminals together (brake). That is also the state at boot, in
   reset, and after a watchdog timeout. The board itself is
   direction-neutral: which relay raises the desk, and which rocker is
   which, is set only in `desk.yaml`, so a motor or handset wired either
   way round must be fixable in configuration.
3. Speed is set by a low-side PWM MOSFET at 20 kHz, ramped 0 to 100 %
   over 500 ms and down over 300 ms. Relays change state only with PWM
   at 0 and at least 50 ms after it reached 0.
4. Hardware watchdog: the firmware toggles a KICK line once per 5 ms
   control-loop iteration. If that stops, motor drive must be removed in
   hardware within roughly 100 ms, regardless of what the ESP32's PWM
   peripheral or GPIOs keep doing.
5. All drive lines are off from power-up until firmware takes control,
   and through reset and boot.
6. Motor current is measured and read on ESP32 ADC1 (GPIO2), over the
   full range the supply can deliver, for end-stop and stall detection.
7. The handset is fed 3.3 V and its two rockers are read on GPIO9 and
   GPIO10. The 29 V rail must never reach the handset.
8. Screw terminals break out I2C (SDA/SCL) and 3.3 V power for a
   future time-of-flight sensor. Not used yet.
9. A supply connected with reversed polarity must not damage anything.

## Parts as built

Some schematic symbols are library stand-ins; check against the real
part, not the symbol.

| Ref | Real part |
|---|---|
| U1 | ESP32-S3-DevKitC-1 |
| U2 | 74HCT123 (DIP-16) |
| U3 | 74HCT08 (DIP-14) |
| U4 | ACS712ELCTR-05B (SOIC-8, on a DIP adapter) |
| U5 | LM2576HVS-5.0 (TO-263-5) |
| K1, K2 | Songle SRD-05VDC-SL-C |
| Q1 / Q2 | BC337 / BC327 |
| Q3, Q4 | 2N7000 (TO-92) |
| Q5 | IRLZ44N (TO-220) |
| D1, D7 | SB560 |
| D4 | P6KE36CA |
| D8 | SB560 |
| L1 | 330 µH, exact part not chosen yet |

Other values are as shown in the schematic.

## What to deliver

1. A probability that the board works as specified, with reasoning.
2. Defects, ranked: **board-killing** (it cannot work or something gets
   damaged), **functional** (a requirement above is not met), **marginal**
   (works, but with little or no margin), **cosmetic**. For each give the
   evidence: net, pins, and the datasheet figure it rests on.
3. Confirmation that every symbol pin maps to the right function on the
   real part and its footprint.
4. Power-up, boot, reset, run, stop and fault sequences walked through;
   ratings checked (voltage, current, power, thermal) for every part in
   the motor and supply paths; logic levels and timing between firmware
   and hardware.
5. What you could not verify, and why.
