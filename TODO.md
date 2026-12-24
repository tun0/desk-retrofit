# TODO

Working list of what's outstanding. Not a durable doc like `README.md` /
`APPENDIX.md` — check items off once done or superseded, don't delete them.

## Open work, in order

### Now, with the parts in hand (before ordering the PCB)

All of these can be done with revision 1's salvaged parts and the stock on
hand.

- [x] Measure the female-header-plus-devkit-pin height: parts under the
  devkit assume ~11mm (README §6.5), not measured. Decides the spacer strip.
  Measured: 11.2mm board to devkit underside on the headers in hand; a
  socketed U2/U3 is under 8mm. No spacer strip.
- [x] Lead bends: SB560 bodies short enough to lie flat on the 12.7mm
  pitch (D1, D7, D8; use 15.24mm if not). Done: revision 1's D1 lies flat
  on the same 12.7mm footprint.
- [x] Lead bends: D4/D9 (P6KE, DO-15) for the 10.16mm pitch (~1.3mm per
  side to bend), once they arrive from TME. Derived, not measured: a
  maximum JEDEC DO-15 body (7.6mm) leaves ~1.3mm per side for a ≤0.86mm
  lead, relatively more room than the SB560 that lies flat on revision 1
  (1.6mm for a ~1.3mm lead); 10.16mm is KiCad's standard DO-15 pitch.
- [x] Q5's 1.1mm holes against the IRLZ44N's leads: TO-220 leads are up to
  ~0.9×0.5mm, tight for a plated drill tolerance. An oval drill along the
  pad's 2.6mm axis fits the lead's diagonal and keeps the 1.04mm
  gate-to-drain gap; a 1.2mm round drill leaves a 0.15mm ring, and wider
  pads close that gap.
  Done: revision 1 fitted this IRLZ44N in KiCad's stock TO-220 footprint,
  which has the same 1.1mm drills.
- [x] C1 (2u2): an X7R ceramic (a Y5V/Z5U can lose most of its capacitance,
  shortening the ~100 ms watchdog to 20–50 ms), seated under ~9.5mm, and
  its body thickness (a 2.2µF disc can be 3–4mm) against U3's socket and
  C6: its courtyard clears the socket by 0.09mm.
  Checked: the part on hand is a 2.2µF 50V aluminium electrolytic (~11mm
  tall, polarised, leaky), so it doesn't qualify; an X7R ceramic is on
  SHOPPING_LIST.
- [x] U4's adapter width against C2 (0.86mm clear if it is 10.16mm square).
  Measured ~11.6mm square: ~0.1mm from C2's body, and flush with the left
  board edge.
- [x] Board change: move C2 and C3 1.27mm right (clear of the 11.6mm
  adapter), then re-route; batch with any other board changes. Done in the
  100×100mm re-place: the adapter now has ~1.9mm to C2's body and ~2mm to
  the left edge. Superseded: U4 is now a bare SOIC-8 on the board, no
  adapter (README §6.5).
- [x] Terminal blocks: the Degson body against the Xinya footprint's depth,
  and the wire entry facing the board edge (all six put the footprint's
  chamfered side outward). H3 takes a 7mm washer: TB4's body is ~2.2mm
  from its rim. Checked: the Degson blocks sit inside revision 1's
  outline of the same footprint, wire entry on the marked side.
- [x] The J2 pigtail's gender against the handset connector: they should
  not mate. Settled by construction: J1/J2 are the two halves of the
  handset extension cord, so J2 has the handset connector's gender and J1
  the motor housing's; only J1-into-J2 mates, and that carries no power.
- [x] Relays (fitted on revision 1: beep them there, or once desoldered).
  On an unpowered SRD-05VDC-SL-C, beep
  COM to the contact pin that lands on the pad in line with A1 (the coil
  pin on the Q3/Q4 drain side); it must be closed (NC). The Hongfa
  footprint's 5-pin pattern is mirror-symmetric, so a Songle can fit with
  NC and NO swapped. That still brakes at rest (both relays then rest on
  MRET, shorting the winding), but reverses direction until `desk.yaml`'s
  `relay_up`/`relay_down` are swapped.
  Checked on revision 1's K1 (same Hongfa footprint): COM closes to the
  contact on the VSW pad (pad 12, nearer the board edge there), open to
  the one toward K2 (pad 14, MRET). The footprint's NC/NO match the Songle.
- [x] Measure on the stock desk, through the handset extension cord: cut
  it near the middle (both halves become the J1/J2 pigtails anyway) and
  rejoin it with Wago connectors. Meter in series on **black (supply +)**,
  10 A input (the stock desk starts with no soft start, which would blow a
  mA-range fuse); on the stock desk supply current is motor current, and
  black's polarity doesn't flip with direction. Voltage across black/red
  (the PSU under load) and yellow/white (what the motor gets). Min/max mode
  if the meter has it.
  - Running current, raising with the desk's normal load, steady,
    mid-travel; lowering too. **This one decides before ordering:** at
    ≥ ~1.6 A the cap and stall thresholds have no room under the supply
    limit, and the approach needs rethinking rather than tuning (README
    §7.2), possibly with a VSW sense input on the board.
    Done: raising 3.0–3.5 A, not steady (MAX hold 3.68 A, above 4 A
    seen); lowering 0.5–0.7 A; supply 29.7 V idle, 29.0 V raising. The
    supply holds its voltage at twice its label, so it is not a 1.8 A
    limit, and the design was revised rather than tuned: U4 is the -20A
    part, power tracks are 1.35mm, the firmware caps current at every duty
    at 5 A by default (README §2.4, §5 correction 17, §7.2).
  - Stall: a wooden post (a 2x2 is plenty) standing on a leg's foot bar,
    right beside the column, under the top bar; a little longer than that
    gap at the desk's lowest position, ends cut square, taped or zip-tied
    to the column. The load stays inside the leg and nothing touches the
    floor, so it can't slip. Lower slowly, hold the rocker 1–2 s once it
    bears, hands clear. The PSU's limit caps the force, but not low:
    roughly what lifts the rated 40 kg plus the ~20 kg top and frame,
    with the desk's own weight added when lowering, so ~70–100 kg on the
    post (inferred). A 38 mm square softwood post buckles near 35 kN. The current is the real
    limit; the supply voltage shows whether it holds, folds back or
    hiccups. Set `stall_current` to that limit minus ~0.1 A (U5's draw
    from the same supply) minus ~0.1 A (sensing tolerance). `cover.py`
    caps it at 1.8 A and `PEAK_DUTY` assumes 1.8 A: revisit both if the
    limit is well above the label. Only firmware depends on this, so it
    can wait for bench step 4 if need be.
    Not done, dropped: it assumed the supply caps the force, and it does
    not, so the stock handset would push the post with whatever the
    supply gives before its trip. The firmware's cap is checked on the
    real board instead (bench steps 7 and 8).
  - At an end stop the current should fall to ~0 (the limit switch's
    diode blocks), which the 0.10 A end-stop threshold relies on.
    Not yet measured: moved to its own item below.
- [x] At an end stop, the stock desk's current should fall to ~0 (the
  limit switch's diode blocks), which the 0.10 A end-stop threshold relies
  on. Same setup as above, meter in series on black: run into the top and
  bottom stops and read the current once the desk stops.
  Done, 10 A range: bottom stop 0.000 A, top stop 0.001 A, the same with
  the rocker held toward the stop and released. Both diodes block well
  under the threshold. (The 1 A range gave 0.031 A at rest and 1.244 A
  pressing; not real current, since the 10 A range read 0.000 for the
  same thing. Its fuse is suspect: check before using that range.)
- [x] Meter the transistors in hand: revision 1 never ran, so their
  pinouts are claimed, not proven. Diode mode, one of each type (each
  2N7000 batch). Hold a TO-92 flat face toward you, leads down: pins
  1-2-3 left to right; the board's flat-side silkscreen faces the same
  way. Expected:
  - BC337 (Q1) and BC327 (Q2): C-B-E. The base is the pin that conducts
    to both others (NPN: red on base; PNP: black on base, ~0.6–0.7 V).
    B-E reads a few mV above B-C. An hFE socket settles C against E: a
    swapped pair reads only ~5–20.
  - 2N7000 (Q3, Q4): S-G-D. Short all three legs first (a charged gate
    turns it on); then red on S, black on D gives ~0.7 V (body diode),
    reversed OL; the gate is OL to both. Some vendors' parts differ.
  - IRLZ44N (Q5), printed face toward you, leads down: G-D-S, tab = D.
    Red on S (right), black on D (middle) ~0.5 V; tab beeps to the middle.
  Done on spares from the same stock: every type read as expected, so
  the footprints' pin orders stand.
- [ ] Order the parts: every open line in SHOPPING_LIST.md, most at TME
  (ICs, U4, C1, C10, C12, TVS diodes, BAT85, L1). Check the "likely on hand"
  resistors and capacitors against the assortment first, so nothing needs
  a second order. Independent of the measurements above, so it need not
  wait for them.
- [ ] Order from `make fab` (in schematics/gen/: copper, mask, silkscreen,
  outline and drill, zipped in `schematics/fab/`), not the milling
  `make gerbers` or the board's saved plot settings (no mask, no outline).
  Run it right before uploading: `schematics/fab/` is gitignored, so a zip
  older than the board goes unnoticed. Check the PTH file has the 0.6mm
  power-via tool.
- [x] Check JLCPCB's minimum PTH annular ring against Q5's 0.2mm (1.5mm
  pads on a 1.1mm drill, narrowed for the 1mm gate-to-drain gap, README
  §6.5). If it is below their minimum, a 1.0mm drill still takes the
  IRLZ44N's leads (measure one first).
  Checked (jlcpcb.com/capabilities, Dec 2026): 2-layer 1 oz PTH ring 0.18mm
  absolute minimum, 0.25mm recommended; through-hole tolerance +0.13/-0.08mm.
  Q5's 0.2mm passes, under the recommendation. Kept: a 1.0mm drill would
  reach 0.25mm, but can finish at 0.92mm, under a worst-case TO-220 lead's
  ~1.1mm diagonal. Vias (0.3mm and 0.2mm rings) are fine.

### Assembly, before first power

- [ ] Leave R24 (the +5V link) out at first and power the board from the
  bench supply: with R24 out only U5 sees it, and 5V_BUCK should sit at
  ~5 V (a light load such as 100 Ω across C5 helps). Then fit R24 (a wire
  link). Leave the DNP insurance footprints empty.
- [ ] Inspect after assembly (loupe, then a meter's continuity beep on each
  pair named). Worst first, each puts 29V on +5V: U5 pins 1/2 (VSW and
  the switch node, 0.6mm by the package) and U5 pin 4 (FB) soldered
  (open, U5 drives its 4–7A current limit into +5V); D9 is the backstop.
  Then MRET to GND, which bypasses Q5 (full voltage, no soft start or
  cap): the GND pour sits 0.5mm from every MRET pad (K1.14, K2.14, D1.2,
  Q5.2), and the MRET track 0.5mm from Q5.3. The GND pour sits 0.5mm from
  every other 29V pad too (a bridge there shorts the supply into its
  limit or bypasses U4). The rest bypass U4 or D8: U4.2 to U4.3 (MOT_2 to
  K2_COM, 0.67mm by the package; every move then reads ~0 A and stops as
  at an end stop), VIN past
  TB5.2, VSW past D8.2 (VIN), and TB4's/TB5's own pads (0.54mm). Then
  +5V beside 3.3V copper (5V into the ESP32): a +5V track 0.26mm from a
  +3V3 track for ~15mm (back-feeds the devkit's 3V3 rail), +3V3 0.24mm
  from C5.1, U1.15/U1.16 (SW_A/SW_B) 0.27mm from a +5V track, KICK_IO
  0.22mm from R7.1, and HND_B 0.21mm from L1.2.
- [ ] Fit a new U5 from the order, not the one salvaged from revision 1:
  that one ran with no inductor or catch diode (so in its current limit)
  and was then hot-air reworked; one that sticks on puts 29V on +5V with
  only D9 to stop it. Keep the salvaged one for bench experiments.
- [ ] Unpowered, sockets empty: no continuity from `/WDOG` (U3.1/4/9) or
  U3's outputs (U3.3/6/8) to KICK, DIR_A, DIR_B or PWM, on either side of
  R14–R17. One bridge there bypasses the watchdog.

### Bring-up bench, in this order

Steps 1 and 2 don't need the new board either: the firmware runs on the
bare devkit, and the watchdog can be breadboarded once the 74HCT123 arrives.

- [ ] 1. Flash the firmware (it compiles cleanly on ESPHome 2026.10.2; never
  flash-tested). After a few moves, reconnect the log and check the
  "control task stack unused" line (of 4096 bytes; under ~512 means grow it).
- [ ] 2. The watchdog on its own, before anything else is trusted: WDOG low
  with no kick, high while kicked, low again ~100 ms after the last kick.
  Scope U2's Q, and measure the timeout cold and warm (D10's leakage
  shortens it with heat, the safe direction). Pass: ≥ 60 ms both ways. The
  late-tick rule (40 ms) plus an ignored kick (~10 ms) plus an IDLE tick
  (5 ms) need ~55 ms, and C1's DC-bias loss eats into the nominal ~100. An estimated retrigger-time formula (not
  in TI's datasheet) puts trt near 9.7 ms at 100k/2.2 µF, about the 10 ms
  kick period; if it holds for a cap this large, every other kick is
  ignored: still safe (U2 times out ~100 ms after the last accepted
  kick), but the 40 ms late-tick rule then has ~50 ms margin, not ~60.
  Then mid-move: block the task for > 40 ms (late-tick fault), and stop
  kicking with GPIO4 held high (drive must stop within ~100 ms with the
  PWM still running; scope Q5's gate).
- [ ] 3. With the motor disconnected and the FET off: energise K1, then K2,
  and log the ISENSE shift. The ACS712 is a single Hall element; a relay
  coil's stray field could offset it by ~0.1 A (enough to miss an end
  stop in one direction), and over 0.3A false-trips `SETTLING`'s "current
  with the FET off" check on every move. Each move now re-takes the zero
  in `SETTLING` (relay on, Q5 off, README §7.2), so under 0.3 A the shift
  is absorbed; log it anyway, against 0.3 A.
- [ ] 3b. Handset supply reversed on TB1/TB2 (swap the pigtail's 3V3/GND
  briefly): the log shows "both rockers read pressed at boot", and no
  rocker moves the desk until rewired and rebooted.
- [ ] 4. Power: 3V3 at the devkit during WiFi transmit with the motor
  running (the clone's Schottky plus the AMS1117's dropout leave little
  margin on a low-tolerance buck).
  **Gate: steps 5 and 7 before the desk is attached.** The running
  current is measured (3–3.5 A raising, 0.5–0.7 A lowering); the default
  caps (5 A `stall_current`, 2 A `stall_current_down`) leave ~1.5 A and
  ~1.3–1.5 A of margin, and logged currents from real moves decide whether that holds.
  A raise whose filtered current sits at 4.5 A or more (90% of the cap) for
  300 ms in all faults.
- [ ] 5. Current sensing: ISENSE against a meter at equal current in both
  directions at ~50% duty (motor tracks run under and beside U4, and with
  K2 energised U4's leadframe sits on the switching node), and during a
  WiFi burst with a relay on (U4's zero follows +5V).
- [ ] 6. Scope Q5's gate at 20 kHz: ~73mm of gate track; R21 (10Ω) damps
  the follower, change it (22–47Ω) if it still rings.
- [ ] 7. The current cap: start against a blocked leg (current stays at
  the cap, then "stall: too long at the current cap" ~0.3 s after it
  first nears it, or "stall: held at the current cap" if the ramp stops
  gaining first), the same lowering (2 A cap), hit an obstruction mid-ramp
  and at full speed (current back at the cap within a tick), release
  the rocker just after (the FET off at once in `STOPPING`), and a
  heavy-load raise, logging current (no false trip; a sample at the cap
  cuts the duty to ~0.43, and the climb back at the 3–3.5 A running
  current counts toward the stall time only above 1.25× it, README §7.2:
  a full raise with a few peaks past 5 A must not fault).
  After a full-travel raise, feel D8 and the power tracks (D8: ~2 W,
  README §6.1). Nuisance faults to look for: a quick
  release-and-reverse while the desk still coasts can show >0.3A in
  `SETTLING` and fault; an unloaded descent may draw under the 0.10A
  end-stop threshold and stop as "at bottom". At the bottom stop, a
  second down press should be refused ("saw no current") until a move up.
  Repeat the blocked-leg stall after a long run, motor warm (the stall
  timing should stay ~0.3 s), and log a short down tap (released at about
  half the ramp): it must see 0.35 A, or it marks a dead end.
- [ ] 8. Deliberate stall at full speed: scope VSW, +5V and the current
  (ISENSE), and check the cap catches it within a tick or two at
  `stall_current` and the move faults, without VSW folding or the ESP32
  resetting. The supply holds 29 V past 3.5 A, so a hard stall should no
  longer brown the board out (README §5 correction 17). Also log the "Desk
  supply voltage" sensor against the scoped VSW while running heavy; move
  `supply_fault_voltage` (20 V) if VSW sits near it.

### Later, or only if needed

- [ ] Re-parameterise `enclosure/shell.scad` for the 100×100mm board: pcb_w,
  pcb_h, the mounting holes (H1 is mid-left edge, at y 51.6), the USB
  access and both pigtail holes don't match this layout. The devkit's
  antenna hangs ~6.5mm past the left edge (top-left, ~13mm up on the
  headers), so the shell needs room there, and the USB-C sockets face
  into the board ~58mm from the left edge: a lid opening or a right-angle
  adapter reaches them. C4 (⌀10mm, ~20mm tall) sits ~1.4mm from the right
  edge.
- [x] If WiFi range is poor: a ~13×13mm B.Cu GND patch beside the antenna
  clear area (x 46–59, y 17–31) hangs off U2.1 alone, stitch or remove
  it; GND pour also comes within ~5mm of the antenna below it. Superseded:
  the antenna now hangs past the board edge, with no copper beside it.
- [ ] If EMI shows: MOT_1/MOT_2 run past U4, along the left
  edge.
- [ ] Only if handset ESD shows up: a small cap or TVS on HND_A/HND_B at
  TB1 (~2m of unshielded wire into a GPIO, only R3/R4 (1k) in series).
- [x] Watchdog readback (deferred): R7 open, C1 shorted, D10 shorted or
  leakage at U2.15 holds WDOG high after the first kick, and nothing would
  notice. R27/R28 (DNP footprints, 10k/20k from WDOG into GPIO6) plus a boot
  self-test (no kick → low, kick → high, stop → low within ~150 ms) would.
  It only matters if that fault coincides with a firmware hang; bench step
  2 catches the assembly-time cases.
  Done: footprints in, and the firmware runs the self-test when
  `watchdog_readback_pin: GPIO6` is set (README §7.2). To use it, fit
  R27/R28 and uncomment that line in `desk.yaml`; not yet run on hardware.
- [ ] Phase 2 (position feedback, presets) not started.


## Schematic layout (schematics/gen/sch.py)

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

## From HANDOFF.md

Came out of a separate claude.ai session. The file itself is removed (it
described the first design; git history has it). Titles only:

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
  "Not yet decided" framing was stale relative to the repo. Superseded:
  the motor runs at 3–3.5 A, so U4 is now the ACS712ELCTR-20A-T (README
  §4.4).
- [x] 7. Confirm two earlier fixes are present. Half held, half didn't:
  `symbols.py` exists and no generator uses `exec()` — confirmed OK. Q1
  was still `IRLB8721` (30V) on the 29-30V rail, not `IRLZ44N` (55V) as
  the earlier session intended — genuinely hadn't survived into the repo.
  Fixed now (`sch.py`, README §6.2/§5 item 9).
- [x] (see "Not yet decided" section at the end of HANDOFF.md too — stale
  on item 6, see above; items 3 and 5's Mouser question still genuinely open)
  Closed with the file's removal: item 3 lives on as APPENDIX §1.6's
  proposal, item 5's Mouser question in README §6.6.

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
- [x] Fifth review round: one solder bridge could bypass the watchdog
  (`/WDOG` and U3's outputs sat 0.2–0.3mm from ungated drive nets) and a
  GND track threaded Q5's gate-to-drain gap; both are now DRC and router
  rules (0.5mm, 0.6mm). D10 discharges C1 into +5V; C9 decouples Q1. (A
  fuse in U5's input was added here and dropped in round six.)
  Firmware: the jump to duty ~0.15 at the cap happens only above 0.39,
  `fault_()` cuts the FET before logging, output pins must be on-chip, the
  late-tick check uses `esp_timer` and restarts after an `IDLE` stall, and
  `wait_idle_` waits for an `IDLE` tick's release, not for loop passes.
- [x] Sixth review round: below duty 0.39 the cap scales duty by
  `stall_current` / current (a blocked motor lands on the cap in one tick,
  not ~10); Q5's drain runs straight to D1 (PWM loop no longer by way of
  both relays); `/WDOG` and U3's outputs keep 0.5mm from +5V and +3V3 too;
  the antenna's clear area runs to the top edge; the fuse in U5's input is
  gone (D9 alone, README §6.5).
- [x] Seventh review round (from scratch): `make fab` exports what a fab
  needs; the firmware refuses moves if current sensing failed to set up;
  a move from Home Assistant stops when the API client or WiFi drops
  (unless a rocker is held); both rockers held stops instead of reversing.
- [x] Eighth review round (from scratch): the current-sensor zero window
  is ±300mV with a stated budget (±150mV could lock an in-tolerance board
  out); three failed ADC reads fault; a Home Assistant move stops only when
  no API client is left; `make fab` writes separate PTH/NPTH drill files.
- [x] Third review round, board: router vias came in at the inflated
  2.4mm (now reset to real size after SES import); 29V copper sat 0.5mm
  from hand-soldered logic pads (now a 1mm DRC rule both ways, board grown
  to 70×104mm to route it); C2 turned so U4's bypass loop is short;
  references must sit 0.5mm nearer their own part than any other; R5/R6
  moved to the handset side as 5k1 (README §4.3).
- [x] Measure R1/R2 before fitting: the zero window (±300mV, README §7.2)
  assumes their ratio within ~1%. Not needed: the window is ±350mV and
  budgets 5% parts.
- [x] U4 carries the full motor current, ~1.8 A (up to ~4.5 A on a blocked
  start if the firmware's current cap failed), and the brake current when
  the relays release onto a motor still turning (back-EMF over the 2.5 Ω
  winding, up to ~9 A for a few ms), through its DIP-8 socket and the
  SOIC adapter (two contacts per side,
  stamped contacts ~1 A each): solder the adapter straight in (the board's
  1.0mm holes take its square header pins), or socket it as on revision 1
  and accept the stamped contacts. A machined-pin socket won't take square
  pins.
  Settled: solder the adapter in (README §6.5). Superseded: the motor
  runs at 3–3.5 A (README §2.4), and U4 is now a bare SOIC-8 on the board,
  no adapter or socket (README §6.5).
- [x] Single-sided milled variant: needs its own placement (the fab
  placement routed single-sided with 39 wire jumpers, README §6.5).
  Dropped: the fab board is the design.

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
  all. Both now cut the duty at `stall_current`, and a ramp
  faults once it stops gaining for `stall_ms` + `ramp_up_ms` (README §7.2).
- [x] The current zero started at 2500 mV and converged in seconds; it is
  now seeded from 64 samples at boot.
- [x] An OTA's flash erase stalled the control task mid-move, so the
  hardware watchdog stopped the desk with no ramp. The start of an OTA now
  ramps the desk down and blocks moves until it ends.
- [x] Config validation: the PWM pin's own `inverted` and the output's
  `power_supply` are rejected, `current_pin` is a pin schema (so the
  pin-reuse check sees it), and `ramp_up_ms` is at least 200 ms.
