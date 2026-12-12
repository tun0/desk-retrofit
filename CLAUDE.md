# Desk retrofit — working context

Reverse-engineered replacement drive for a **Jysk Slangerup** electric
standing desk. Soft start/stop under an ESP32, replacing a stock design that
has no control electronics at all.

`README.md` is the full record: measurements, why each design was rejected,
and the mistakes made along the way. **Read the relevant section before
changing anything in that area** — most of the non-obvious decisions have a
measurement behind them, and several are only correct because an earlier
answer was wrong.

`APPENDIX.md` holds background, rejected alternatives and future work. Nothing
in it is needed to build the current design. **Check it before proposing an
approach or changing a parameter that looks arbitrary** — several obvious
ideas were already tried and rejected for reasons that are not obvious.

Do not read either file in full by default. Section map:

| Need | Section |
|---|---|
| Connector, pinout, polarity | §1.5, §1.6 |
| What was measured and what it proved | §2 |
| Why the other three designs lost | §3 |
| The chosen design | §4 |
| **Wrong turns — read before re-deriving anything** | §5 |
| Part selection traps | §6 |
| Firmware architecture | §7 |
| Position sensing (not yet built) | §8, and APPENDIX §2 |
| Collision detection, PWM, sensing detail | APPENDIX §1 |
| **Already-rejected approaches** | APPENDIX §5 |
| Schematic tooling and its dead ends | APPENDIX §7 |

## Hard invariants

These are safety properties, not preferences. Do not remove or "simplify"
them without explicit discussion.

1. **The watchdog gates drive downstream of the MCU.** A 74HCT123 monostable
   feeds a 74HCT08 that gates all three drive lines. LEDC PWM keeps running in
   hardware after a firmware hang, so stopping PWM in software is not a safety
   measure. The kick must come from the completed control loop, never a timer.
2. **Relays change state only with the FET off and current decayed (~50 ms).**
   Every direction change routes through `SETTLING`. Relay writes are legal in
   `IDLE` only. This is enforced structurally in the state machine — keep it
   that way.
3. **The firmware's current cap is the collision protection, at every
   duty.** The stock supply is labelled 1.8 A but holds 29 V at 3–3.5 A
   (measured, README §2.4), so it does not limit a jammed motor short of
   its own trip (above 4 A, unmeasured). The cap (`stall_current`, and
   `stall_current_down` lowering, README §7.2) is what bounds the force on an obstruction. **Do not fit a larger
   PSU** either: if the cap fails, the supply's trip is the backstop.
4. **Boot state is defined by hardware.** R8/R9/R10 hold the drive lines safe
   before firmware runs. They must stay on non-strapping GPIOs without an
   internal pull-up at reset (GPIO39/MTCK has one; README §4.5).
5. **ISENSE must be on ADC1.** ADC2 is unusable while WiFi is active.

## Conventions

- **The board is direction-neutral.** `MOT_1`/`MOT_2` are connector
  circuits 1/2; no schematic label says up or down. Direction lives only in
  `desk.yaml` (`relay_up:` / `relay_down:`, and which GPIO is which rocker),
  so a motor or handset wired backwards is a config swap. With the measured
  polarity (README §1.6) K1 (`DIR_A`, pulls `MOT_1` to `MRET`) raises the desk.
- **Only the supply pair's polarity matters.** D8 (series Schottky after
  TB5) blocks a reversed supply; `VIN` is the supply before it, `VSW` after.
- **Both relays off = brake** (both winding ends on VSW), matching the OEM
  rest state. This is also the boot state and the watchdog-timeout state.
- Connector circuit numbering is a **project-local convention** defined by the
  README §1.6 diagram. The housings have no legible moulded numbers, and Molex
  numbering may differ. Never assume it matches a datasheet or a bought cable.

## Known constants

Do not re-derive these. The source column says which were measured on the
desk and which come from the PSU label or the JYSK manual (README §1–§2).

| | | Source |
|---|---|---|
| Supply | 29.0 V, 1.8 A, 52.2 W | label |
| Supply under load | holds 29.0 V at 3–3.5 A (29.7 V idle); not a 1.8 A limit | measured, README §2.4 |
| Motor current | raising 3–3.5 A, not steady; lowering 0.5–0.7 A | measured |
| Winding | 2.5 Ω, single motor, shaft to second leg | measured |
| Travel | 500 mm, ~25 mm/s | manual |
| Duty cycle | 10% at half load, or 2 min continuous | manual |
| End stops | diode-bypassed limit switches, passive; in the leg | diodes measured, position inferred |
| Connector | Molex Mini-Fit Jr., 4.20 mm, 4 circuit dual row | measured |

## Layout

```
APPENDIX.md    background, rejected alternatives, phase-2 analysis
SHOPPING_LIST.md  purchase-ready BOM, grouped by supplier
REVIEW_BRIEF.md   brief for an independent schematic review
enclosure/     3D-printable shell with a sliding top cover (OpenSCAD); OUTDATED,
               sized for an earlier board, not the 100x100 one (TODO.md)
               shell.scad     <- parametric source; component_clearance is
                                  an estimate, not measured - see its own
                                  comment before trusting it against real parts
               shell.stl      <- generated; re-export after any shell.scad edit
schematics/    schematic KiCad 7 format (board KiCad 10), symbols embedded, no external libs
               desk.kicad_sch/.pdf/.svg  <- the schematic, human-facing
                                  (rejected variants dropped once this was
                                  finalised — see APPENDIX §7)
               desk.kicad_pcb    <- the PCB layout, human-facing
                                  (100x100mm, 2-layer, not yet ordered - README §6.5)
               desk.kicad_pro    <- project settings, tracked deliberately
                                  (holds real DRC rules; NOT gitignored)
               desk.kicad_dru    <- custom DRC rules: via-to-pad, 29V-to-logic, watchdog-
                                  bypass and Q5-gate clearances (README §6.5)
               fp-lib-table      <- registers gen/local.pretty/ as a footprint lib
               3dmodels/         <- render-only models KiCad doesn't ship (README §6.5)
               NETLIST.md      <- connectivity reference, human-facing
               gen/            <- generator + its dependencies (machine-facing)
                 sch.py            <- the schematic generator
                 schlib.py         <- drawing primitives
                 symbols.py        <- shared symbol library (see below)
                 espressif.kicad_sym <- vendored ESP32 symbol (see its header)
                 local.pretty/     <- project-local footprints not in stock KiCad libs
                 sync_pcb.py       <- "Update PCB from Schematic", scripted (see its header)
                 reroute_pcb.py    <- strip-and-reroute the PCB from scratch (see its header)
                 place_refs.py     <- places silkscreen refs, terminal labels and the rev mark
                 drc_check.py      <- DRC + schematic parity per board, run by `make check`
                 netlist_text.py   <- renders a .kicad_sch as plain text
                 find_*.py         <- schematic-quality checkers, run via `make check`
                 custom_isolate.py <- isolation-milling toolpath generator, `make mill`
                                      (default - generates directly from KiCad's own
                                      copper boundary via Shapely, see its own docstring
                                      and APPENDIX §7.2)
                 mill.tcl          <- FlatCAM isolation-milling driver, `make mill-flatcam`
                                      (fallback; `make mill-pcb2gcode` is another - see
                                      APPENDIX §7.1/§7.2)
                 fix_travel_jumps.py <- FlatCAM-only G-code post-processor, see its header
                 verify_isolation.py <- per-pixel toolpath/copper verification, `make verify`
                 snapmaker_header.py <- patches raw G-code with the header the Snapmaker
                                        touchscreen requires to load a file at all
                 feedrate_stresstest.py <- isolated single-pad-shape feed-rate calibration
                                      coupon generator (standalone, not wired into `make`)
                 tracknet_stresstest.py <- track-network feed-rate calibration coupon
                                      generator - neighbouring-copper spacing, not a single
                                      shape's own corners (standalone, not wired into `make`)
                 Makefile          <- `make` regenerates .kicad_sch/.pdf/.svg;
                                      `make fab` writes the fab order's gerbers/drill zip;
                                      `make mill`/`mill-flatcam`/`verify` drive milling
my_components/desk/   ESPHome external component (cover platform)
desk.yaml             example ESPHome config
tools/flatcam.sh      launcher for the local FlatCAM Evo install (`make mill-flatcam`)
```

**Schematics are generated, not hand-edited.** Edit `schematics/gen/sch.py`
and re-run; do not edit the `.kicad_sch` directly or the change is lost.

```sh
cd schematics/gen && make        # regenerate desk.kicad_sch/.pdf/.svg
cd schematics/gen && make check  # schematic checkers, then board DRC + schematic parity
```

`make` regenerates `../desk.kicad_sch`/`.pdf`/`.svg` if the generator changed.
The `.kicad_sch` target is marked `.PRECIOUS` in the Makefile — without that,
GNU Make treats it as a disposable intermediate in the `.py → .kicad_sch →
.pdf` chain and deletes it after export, which would delete a tracked file.
Don't remove that line.

## Open work

- **The revision-2 PCB is laid out but not yet ordered.** Synced to the
  schematic and re-placed onto 100×100mm (README §6.5 "Revision 2 layout").
  Before ordering: the open items in `TODO.md`'s ordering section (end-stop
  current, metering the transistors, ordering the parts, `make fab` right
  before upload). After any schematic change, run
  `gen/sync_pcb.py`, re-place what it stages, then `gen/reroute_pcb.py`,
  re-add the hand copper README §6.5 lists (a reroute strips it), and
  `gen/place_refs.py` (last, so it sees the stitching vias);
  `make check` fails while board and schematic disagree.

- The firmware compiles on ESPHome 2026.10 but has not been flash-tested;
  what is open is bench work (`TODO.md`).
- Phase 2 (position feedback, presets) is not started. See README §8.

## Working style

- This project's value is in the reasoning, not the artefacts. When a decision
  changes, update `README.md` with **why**, including what was believed before.
  §5 exists because several conclusions only make sense against an earlier
  wrong answer.
- Prefer stating what is measured versus what is inferred. The README is
  careful about that distinction; keep it.
