# TODO

Working list of what's outstanding. Not a durable doc like `README.md` /
`APPENDIX.md` — check items off once done or superseded, don't delete them.

## Schematic layout (schematics/sch.py)

- [x] **Snap all coordinates to KiCad's grid.** Done in `schlib.py`
  (`GRID`/`_snap`/`_snap_pt`, applied in `wire`, `place`, `pin`, `junction`).
- [x] **J2 (motor housing connector) placement/routing.** Settled — see
  `sch.py`.
- [x] **Rocker divider cluster (R3–R6) + J4 (handset connector).**
  Settled — see `sch.py`.
- [x] Re-run the full detector suite (diagonals / shorts / crossings /
  body-crossings). Now persisted as `schematics/gen/find_*.py`, run via
  `make check`. Found one bug in the checker itself (diagonals false
  positives from checking pre-snap coordinates), fixed; the 15
  crossings/6 body-crossings that remain are legitimate unconnected
  crossings and cosmetic-only body proximity, not defects.
- [x] Full visual re-render/review of `desk`. Done (task #11).

## Deferred ideas

- [x] Consider replacing hand-drawn symbols (`schlib.py`/`symbols.py`) with
  real local KiCad libraries where cleaner ones exist. Done — tasks #1-10
  migrated relays, logic ICs, MCU, connectors, passives and power flags to
  real KiCad library parts.

## From HANDOFF.md — not yet applied

Came out of a separate claude.ai session; ground rules and full detail are in
that file. Titles only, for a quick glance:

- [x] 1. Replace 2N7002 with 2N7000 (through-hole). Done — `sch.py` Q2/Q3
  now `2N7000`; added the missing BOM row (README §6).
- [x] 2. Record the 74HC122 investigation as a negative result. Done —
  `APPENDIX.md` §5.7.
- [x] 3. Propose a use for the spare half of the 74HC123. Written up as a
  proposal (not implemented, per HANDOFF's own instruction) in
  `APPENDIX.md` §1.6: a second, hardware-enforced ~30s continuous-run
  timeout.
- [x] 4. Note the through-hole constraint in the BOM. Done — `README.md`
  §6.5, adapted for parts that changed since HANDOFF was written (TC4427
  dropped, replaced by the already-through-hole discrete BC337/BC327).
- [x] 5. Record sourcing constraints (Netherlands). Done — `README.md`
  §6.6 (Digikey/Farnell ruled out with reasons, two-order pattern,
  Mouser left open, substitutes list). TC4427 substitute dropped, not
  applicable since the driver is discrete BC337/BC327 now.
- [x] 6. Pin down the current sensor specification. Already decided in the
  schematic, just not narrated where HANDOFF looked: `symbols.py` imports
  `ACS712ELCTR-05B` for U4 (bidirectional, 5A range — exactly HANDOFF's
  two requirements), and README §4.4 already assumes this part. HANDOFF's
  "Not yet decided" framing was stale relative to the repo.
- [x] 7. Confirm two earlier fixes are present. Half held, half didn't:
  `symbols.py` exists and no generator uses `exec()` — confirmed OK. Q1
  was still `IRLB8721` (30V) on the 29-30V rail, not `IRLZ44N` (55V) as
  the earlier session intended — genuinely hadn't survived into the repo.
  Fixed now (`sch.py`, README §6.2/§5 item 9).
- [ ] (see "Not yet decided" section at the end of HANDOFF.md too — stale
  on item 6, see above; items 3 and 5's Mouser question still genuinely open)

## Known gaps (already tracked in CLAUDE.md "Open work")

- [x] ERC has never been run on any schematic. Run this session (task #11):
  127 violations, all triaged as documented gaps or convention artefacts.
- [x] Relay module active-high vs active-low polarity is unverified.
  Moot - K1/K2 are bare relays with their coils driven directly by
  Q3/Q4/D2/D3 (see NETLIST.md Drive section, README §6.3), not a
  driver-included module with its own logic-level input. Boot-safe
  behavior is by construction: R8–R10 hold the AND-gate inputs low
  at boot, which holds Q3/Q4 (logic-level N-channel) off, which holds
  both coils de-energized - matching CLAUDE.md's "both relays off =
  brake" boot-state invariant with nothing left to verify against an
  external module's polarity.
- [x] `read_current_()` in `desk_cover.cpp` is a stub (IDF 4.x vs 5.x ADC call).
  Implemented; compiles on ESPHome 2026.10, not flash-tested (README §7.3).
- [ ] Phase 2 (position feedback, presets) not started.

## Board revision 2 (after the first fab board, README §5 item 14)

- [x] Fix the schematic: buck inductor + catch diode, VSW joined to the
  supply, 2N7000 pinout, U2 timing pins, HCT parts, unused inputs. Done in
  `sch.py`.
- [x] Bring `desk.kicad_pcb` in line with the schematic: add L1 and D7,
  re-attach U1's 42 unconnected pads, apply the changed nets (U5.2, VSW,
  U2.14, Q3/Q4, the grounded spare inputs), re-route. Done: synced with
  `gen/sync_pcb.py`, re-placed onto 70×85mm with low parts under the
  devkit, re-routed at fab rules (README §6.5 "Revision 2 layout"). Since
  grown to 70×92mm, with every two-lead part lying flat, then to 86×99mm
  for the 1mm 29V-to-logic clearance.
- [x] Run `kicad-cli pcb drc --schematic-parity` before ordering, and add
  it to `make check`. Done: `gen/drc_check.py`, run by `make check`; fails
  on anything but silkscreen. Proven to fail with a footprint deleted.
- [x] Fourth review round: the board is 86×99mm (within JLCPCB's 100×100
  tier, not 70×104); Q5 has 1.5mm-wide pads (gate to drain 1.04mm); D9 (6.8V
  TVS) clamps +5V; rocker GPIOs use their internal pull-ups again (an open
  R3/R4 floated them); the firmware drops duty to ~0.15 at the cap instead
  of stepping through the ~4.5 A peak, cuts the FET in STOPPING, faults on
  current with the FET off, re-measures the zero on fault clear, kicks in a
  critical section, and caps settle_ms at 500 ms.
- [ ] Inspect before first power: no bridge between U5 pins 1 and 2 (VSW and
  the switch node, 0.6mm apart by the package; D9 is the backstop), and none
  at the ~0.5mm 29V-to-29V and 29V-to-GND spots the 1mm rule doesn't cover:
  MOT_1 around TB4.2, K2_COM past K1.14 and U4.2, VIN past TB5.2 and D8.1,
  MOT_1 past U4.5. A bridge there bypasses U4, D8 or the soft start rather
  than reaching logic.
- [ ] Bench at bring-up: ISENSE at equal current in both directions at ~50%
  duty (with K2 energised U4's leadframe sits on the switching node), and
  ISENSE during a WiFi burst with a relay on (U4's zero follows +5V).
- [x] Third review round, board: router vias came in at the inflated
  2.4mm (now reset to real size after SES import); 29V copper sat 0.5mm
  from hand-soldered logic pads (now a 1mm DRC rule both ways, board grown
  to 70×104mm to route it); C2 turned so U4's bypass loop is short;
  references must sit 0.5mm nearer their own part than any other; R5/R6
  moved to the handset side as 5k6 (README §4.3).
- [ ] Check Q5's 1.1mm holes against the IRLZ44N's lead size before
  ordering: TO-220 leads are up to ~0.9×0.5mm, so a 1.1mm hole is tight
  for a plated drill tolerance.
- [ ] Consider a small cap or TVS on HND_A/HND_B at TB1: the handset cable
  is ~2m of unshielded wire into a GPIO, with only R3/R4 (1k) in series.
- [ ] Accepted, recheck if EMI or WiFi range is poor: the PWM loop (Q5
  drain to D1 by way of K2's contacts) encloses ~110mm²; GND pour comes
  within ~5mm of the antenna on either side; MOT_1/MOT_2 run under U4.
- [ ] Measure the female-header-plus-devkit-pin height before ordering:
  parts under the devkit assume ~11mm (README §6.5), not measured.
- [ ] Re-parameterise `enclosure/shell.scad` for the 86×99mm board: pcb_h,
  the USB slot and both pigtail holes don't match this layout.
- [ ] Before soldering the relays: on an unpowered SRD-05VDC-SL-C, beep
  COM to the contact pin that lands on the pad in line with A1 (the coil
  pin on the Q3/Q4 drain side); it must be closed (NC). The Hongfa
  footprint's 5-pin pattern is mirror-symmetric, so a Songle can fit with
  NC and NO swapped. That still brakes at rest (both relays then rest on
  MRET, shorting the winding), but reverses direction until `desk.yaml`'s
  `relay_up`/`relay_down` are swapped.
- [ ] U4 carries the full motor current, ~1.8 A (up to ~4.5 A on a blocked
  start if the firmware's current cap failed), and the brake current when
  the relays release onto a motor still turning (back-EMF over the 2.5 Ω
  winding, up to ~9 A for a few ms), through its DIP-8 socket and the
  SOIC adapter (two contacts per side,
  stamped contacts ~1 A each): solder the adapter straight in (the board's
  1.0mm holes take its square header pins), or socket it as on revision 1
  and accept the stamped contacts. A machined-pin socket won't take square
  pins.
- [ ] Confirm the terminal blocks' wire entry faces the board edge: all six
  put the footprint's chamfered side outward; check against a part in hand.
- [ ] C1 (2u2) sits under the devkit on a disc footprint: confirm the part
  in hand is an X7R ceramic (a Y5V/Z5U can lose most of its capacitance,
  shortening the ~100 ms watchdog to 20–50 ms) and seats under ~9.5mm.
- [ ] Single-sided milled variant: needs its own placement (the fab
  placement routed single-sided with 39 wire jumpers, README §6.5).
- [ ] Bench-test the watchdog on its own before anything else is trusted:
  WDOG low with no kick, high while kicked, low again ~100 ms after the
  last kick.
- [ ] Bench, with the motor disconnected: energise K1, then K2, and log the
  ISENSE shift. The ACS712 is a single Hall element; a relay coil's stray
  field could offset it by ~0.1 A, enough to miss an end stop in one
  direction. If it shows, take the zero with the relay energised and Q5 off.
- [ ] Bench, deliberate stall: scope VSW and +5V. Confirm the ESP32 resets
  rather than running on with U2–U4 under their 4.5 V minimum, and log the
  current at full duty against `stall_current` (1.7 A; the buck's own draw
  comes out of the same 1.8 A).

## Firmware

- [x] Watchdog recovery: when kicks resume after a trip, U3 re-enables the
  relay and PWM in the same instant, so the contacts close under load.
  A tick over 40 ms late now faults, and kicking waits for the relays to
  be released (README §7.2).
- [x] Duty-cycle limit (README §4.5): a 120 s bucket draining at 1:9; a
  move starts only with room for a whole `max_run_ms`.
- [x] Rocker release is handled in ESPHome's main loop, which OTA blocks.
  The task now stops the desk itself if that loop stalls 500 ms mid-move,
  and `on_shutdown()` stops it before any reboot.
- [x] Config validation: ramps 50–2000 ms, `settle_ms` ≥ 50 ms, `current_pin`
  GPIO1–10 (ADC1), `max_run_ms` ≤ the duty-cycle budget, no `inverted`,
  `min_power` or `max_power` on the PWM output.
- [x] A rocker held through a stall's brownout reboot restarted the move:
  `trigger_on_initial_state: false` on both rockers.
- [x] The ramp let a blocked motor draw up to ~4.5 A at partial duty; it now
  pauses at `stall_current` and faults if held there for `stall_ms`
  (README §7.2). The late-tick check now times from the last rising kick
  edge, and missed ticks no longer run back to back.
- [x] Rocker debounce: `delayed_on_off: 20ms` on both rockers in `desk.yaml`.
- [x] `desk.yaml` included a `wifi.yaml` that is not in the repo; it now
  uses `!secret` (`secrets.yaml`, gitignored).
- [x] Control task on core 0 shared the core with ESP-IDF's WiFi task; it
  now runs on core 1.
- [x] Travel timeout raised to 35 s (full travel is ~20 s at the nominal
  speed, slower under load).
- [x] The ramp's current cap only paused the duty, and a blocked motor at a
  held partial duty still climbs toward ~4.5 A; `STOPPING` had no cap at
  all. Both now cut the duty 10% per tick at `stall_current`, and a ramp
  faults once it stops gaining for `stall_ms` + `ramp_up_ms` (README §7.2).
- [x] The current zero started at 2500 mV and converged in seconds; it is
  now seeded from 64 samples at boot.
- [x] An OTA's flash erase stalled the control task mid-move, so the
  hardware watchdog stopped the desk with no ramp. The start of an OTA now
  ramps the desk down and blocks moves until it ends.
- [x] Config validation: the PWM pin's own `inverted` and the output's
  `power_supply` are rejected, `current_pin` is a pin schema (so the
  pin-reuse check sees it), and `ramp_up_ms` is at least 200 ms.
- [ ] Flash-test these changes (they compile cleanly on ESPHome 2026.10.2);
  bench-test the late-tick fault by blocking the task for > 40 ms mid-move.
- [ ] Watchdog readback: R7 open, C1 shorted or leakage at U2.15 holds WDOG
  high after the first kick, and nothing would notice. A 10k/20k divider
  from WDOG into a spare GPIO (6/7) plus a boot self-test (no kick → low,
  kick → high, stop → low within ~150 ms) would. Deferred: it only matters
  if that fault coincides with a firmware hang; the bench test above
  catches the assembly-time cases.
- [ ] Scope Q5's gate at 20 kHz: R21 (10Ω) damps the follower; change it if
  it still rings.
- [ ] Bench the current cap: start against a blocked leg (current
  stays at `stall_current`, then "stall during ramp" after ~0.8 s), hit an
  obstruction mid-ramp and release the rocker just after (current falls
  back to `stall_current` within ~50 ms, in `STOPPING` too), and a
  heavy-load raise (no false trip).
- [ ] Scope U2's Q during the watchdog bench test: TI's retrigger-time
  formula puts trt near 9.7 ms at 100k/2.2 µF, about the 10 ms kick
  period. If it holds for a cap this large, every other kick is ignored:
  still safe (U2 times out ~100 ms after the last accepted kick), but
  the 40 ms late-tick rule then has ~8 ms margin, not ~60.
- [ ] At bring-up, measure 3V3 at the devkit during WiFi transmit with the
  motor running: the clone's Schottky plus the AMS1117's dropout leave
  little margin on a low-tolerance buck.
- [ ] Measure the PSU's real current limit, and whether it limits or
  hiccups: switch-mode supplies often limit at 110–150% of the label.
  `stall_current` and U4's ±5 A range assume 1.8 A.
