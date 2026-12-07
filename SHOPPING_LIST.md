# Shopping list

Purchase-ready BOM. Check off as ordered — don't delete rows.

Board revision 2 reuses every part of the assembled revision-1 board (README §5 item 14). Those rows are checked "salvage from revision 1". What is still unchecked is what revision 2 adds or changes.

## Resistors (THT, 1/4W unless noted)

- [x] 10k — qty 4 (R8, R9, R1, R10)
- [x] 20k — qty 1 (R2)
- [x] 100k — qty 3 (R7, R5, R6)
- [x] 4k7 — qty 2 (R3, R4)
- [x] 1k — qty 1 (R11)
- [ ] 10k — qty 1 (R13: Q5 gate bleed, board revision 2). Likely already on hand from the R8–R10 batch.
- [ ] 100k — qty 1 (R12: KICK pulldown, board revision 2). Likely already on hand from the R5–R7 batch.

## Capacitors (THT)

- [x] 220µF, ≥50V — qty 1 (C4) — superseded in board revision 2, see next line
- [x] 220µF, ≥63V, low-ESR — qty 1 (C4, board revision 2: carries ~2 A rms ripple in ramps, and 50 V sat at D4's clamp voltage). Covered by the TME order: Nichicon `UPW1J221MPD` ×2, 220 µF 63 V low-impedance.
- [x] 220µF, ≥10V — qty 1 (C5) — superseded in board revision 2, see next line
- [x] 470µF, ≥10V, low-ESR — qty 1 (C5, board revision 2: 220µF was below the LM2576 stability minimum). Covered by the TME order's capacitor stock: Samwha `RD1V477M10016BB` ×3, 470 µF 35 V. General-purpose rather than low-ESR, which the LM2576 tolerates.
- [x] 2.2µF — qty 1 (C1)
- [x] 100nF (0.1µF), ≥10V — qty 1 (C2)
- [x] 100nF (0.1µF) ceramic, ≥10V — qty 2 (C6, C7: U2/U3 decoupling, board revision 2). From the AliExpress ceramic assortment already on hand, same as C2/C3 — nothing to order.
- [x] 1nF — qty 1 (C3) — superseded in board revision 2, see next line
- [x] 47nF ceramic — qty 1 (C3, board revision 2: ~2 kHz sense bandwidth instead of ~80 kHz). From the ceramic assortment already on hand ("473" present).
- [x] 100nF (0.1µF) ceramic, ≥10V — qty 1 (C8: ADC input cap at ISENSE, board revision 2). From the ceramic assortment already on hand.

## Diodes

- [x] 1N4148, DO-35 — qty 2 (D2, D3)
- [x] SB560, DO-201AD axial — qty 1 (D1). Salvage from revision 1.
- [ ] SB560, DO-201AD axial — qty 2 (D7 buck catch diode, D8 reverse-polarity, both new in board revision 2), plus 2 for the bench indicator below, order 5
- [ ] TVS, 36V bidirectional (`P6KE36CA` or `1.5KE36CA`, axial) — qty 1 (D4), order 5. Was 33V; changed in board revision 2 for standoff margin over the 29 V rail.

## Current sensor

- [x] ACS712ELCTR-05B, SOIC-8 — qty 1 (U4), order 3. Salvage from revision 1 (on its DIP adapter).
- [x] DIP-8 IC socket, 0.3"/7.62mm — qty 1, order 5. Salvage from revision 1. U4 passes the full motor current through it: a stamped-contact socket is marginal (TODO.md), prefer machined-pin or solder the adapter in.

## Transistors

- [x] 2N7000, TO-92 — qty 2 (Q3, Q4), order 10. Salvage from revision 1.
- [x] BC337, TO-92 — qty 1 (Q1)
- [x] BC327, TO-92 — qty 1 (Q2)
- [x] IRLZ44N, TO-220 — qty 1 (Q5), order 3. **Not IRLB8721** (30V VDSS too low for this rail). Salvage from revision 1.

## ICs (THT/DIP)

- [ ] 74HCT123N / CD74HCT123E, DIP-16 — qty 1 (U2), order 3. **Must be retriggerable** — not 74HCT221. **HCT, not HC** (README §5 item 14); a 74HC123 already bought fits the socket but is out of spec on a 3V3 input.
- [x] DIP-16 IC socket, 0.3"/7.62mm — qty 1, order 5. Salvage from revision 1.
- [ ] SN74HCT08N, DIP-14 — qty 1 (U3), order 3. **HCT, not HC**, same reason as U2.
- [x] DIP-14 IC socket, 0.3"/7.62mm — qty 1, order 5. Salvage from revision 1.

## Buck regulator

- [ ] 330 µH power inductor, through-hole — qty 1 (L1, new in board revision 2). Toroid or drum core, current rating ≥ 1 A. Not an axial colour-ring choke. Ferrocore `DPT330A3` (TME, in stock): vertical toroid, 3 A, 0.19 Ω, ⌀16.5 × 9 mm max. `DPT330A1` (1 A) is the fallback. Lead pitch is set by the footprint; the leads are formed to fit. (Fastron `09HVP-331K-50` was the first pick: no stock, MOQ 500.) Why ≥ 1 A: README §6.

- [x] LM2576HVS-5.0/NOPB, TO-263-5 SMD — qty 1 (U5), order 2. Must be the true **HV** variant. Salvage from revision 1 (hot air for the tab). It ran there with no inductor, so if it misbehaves, the second one from the order of 2 is the spare.

## Relays

- [x] Songle `SRD-05VDC-SL-C`, SPDT/Form-C, 5V coil — qty 2 (K1, K2). Fitted. The Omron `G5LE-1-5VDC` ordered from TME arrived as 12V-coil Sanyou parts in a G5LE-labelled bag (all four), and TME had no correct stock to replace them — check the coil voltage printed on the relay itself, not the bag.

## Board-side terminals

- [x] 2-position screw terminal, 2.54mm pitch — qty 6 (TB1-TB6; TB6 added in board revision 2, covered by the 8 ordered), order 8. Degson `DG308-2.54-02P-14-00A(H)`.

## Modules

- [x] ESP32-S3-DevKitC — qty 1 (U1). Row spacing 25.4mm (1") — verify against the unit received.
- [x] 2× 2.54mm-pitch female header, 1×22 position (sockets U1) — covered by inventory.

## Connectors (Molex Mini-Fit Jr., 4-circuit)

- [x] Receptacle housing, 4-circuit — Molex `39-01-2040` — qty 2
- [x] Plug housing, 4-circuit — Molex 5559-04P — qty 2
- [x] Female crimp terminal, 5556 series — qty 8
- [x] Male crimp terminal, 5558 series — qty 8

Also needed: crimp tool, wire for the two pigtails + coupler (20-22 AWG).

## PCB / CNC

- [ ] 70×100mm copper-clad blank, double-sided, 1.5mm — pre-cut to the board's own size, no separate cutout pass needed (see mill.tcl); ASIN `B07RFRVTGB` was for a 150×100mm sheet, needs re-sourcing at this size
- [ ] CNC V-bit, 1/8" shank, 15° — Genmitsu `70V15` (Amazon.nl `B07P99C2FH`)
- [x] End mill set, 10pcs, 0.8-3mm, 1/8" shank — Genmitsu Nano Blue Coat (Amazon.nl `B07P7LGQJ6`) — ordered; originally for the (now-removed) cutout pass, repurposed as the single bit for drilling all hole diameters via circular toolpaths (see mill.tcl) - the 6 vias that were smaller than this set's 0.8mm minimum were widened to 0.8mm in the design instead of sourcing a separate small bit
- [x] DIP IC socket assortment, 66pcs, 6-28 pin — Amazon.nl `B0C442NFWC` (covers the DIP-8/14/16 sockets above). Not needed: sockets salvaged from revision 1.
- [ ] M3 hardware for corner mounting holes (H1-H4, 3.2mm NPTH) — hold off until enclosure is finalized

## Bench test load (preliminary, not on the board)

Dummy motor load and direction indicator for bring-up. Not settled: depends on how the stall-brownout measurements are done.

- [ ] Halogen G4 bulb, 12V 10W — 10-pack (Amazon.nl, ~€6). About 14 Ω hot, 1.2 Ω cold, so calibrate the real V/I curve on the RD6006 before trusting any arrangement. Four in parallel draws the supply into current limit (stall stand-in). Two in series per direction branch for the indicator.
- [ ] SB560 — qty 2, series diode per indicator branch (two branches antiparallel across the motor terminals, so each lights for one direction only and both are dark in brake). Included in the order of 5 above.

## Not purchased (already exists / out of scope)

- PS1, M1, SW1/SW2, D5/D6 — inside the existing motor housing/leg
- Phase 2 parts (VL53L1X carrier + bracket) — not started
