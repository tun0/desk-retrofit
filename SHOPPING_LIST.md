# Shopping list

Purchase-ready BOM. Check off as ordered — don't delete rows.

Board revision 2 reuses every part of the assembled revision-1 board (README §5 item 14). Those rows are checked "salvage from revision 1". What is still unchecked is what revision 2 adds or changes.

## Resistors (THT, 1/4W unless noted)

- [x] R24: a wire link (a resistor lead offcut), or a 0Ω resistor — the +5V link. On hand (checked against the assortment).
- [x] 100k + 10k — qty 1 each (R22/R23: VSENSE divider, VSW / 11 into GPIO7). Likely on hand from the batches below. On hand (checked against the assortment).

- [x] 10k — qty 4 (R8, R9, R1, R10)
- [x] 20k — qty 1 (R2)
- [x] 100k — qty 3 (R7, R5, R6) — R5/R6 are 5k1 in board revision 2, see below
- [x] 4k7 — qty 2 (R3, R4) — R3/R4 are 1k in board revision 2, see below
- [x] 1k — qty 1 (R11)
- [x] 10k — qty 1 (R13: Q5 gate bleed, board revision 2). Likely already on hand from the R8–R10 batch. On hand (checked against the assortment).
- [x] 100k — qty 1 (R12: KICK pulldown, board revision 2). Likely already on hand from the R5–R7 batch. On hand (checked against the assortment).
- [x] 1k — qty 4 (R14–R17: series on KICK/DIR_A/DIR_B/PWM). Possibly on hand from the R11 batch. On hand (checked against the assortment).
- [x] 100k — qty 3 (R18: WDOG pulldown; R19/R20: Q3/Q4 gate pulldowns). Likely on hand. On hand (checked against the assortment).
- [x] 10Ω — qty 1 (R21: Q5 series gate resistor). New value. On hand (checked against the assortment).
- [x] 1k — qty 2 (R3, R4: rocker series resistors, board revision 2, protecting the GPIOs). Possibly on hand from the R11 batch. On hand (checked against the assortment).
- [x] 4k7 — qty 2 (R5, R6: rocker pull-ups, board revision 2). Superseded: R5/R6 are 5k1, see below.
- [x] 5k6 — qty 2 (R5, R6). Superseded: none on hand, and 5k1 is, see next line.
- [x] 5k1 — qty 2 (R5, R6: rocker pull-ups on the handset side, board revision 2; ~0.65 mA through a pressed rocker, which reads low up to ~1.4 kΩ of contact resistance). On hand, nothing to order.

## Capacitors (THT)

- [x] 220µF, ≥50V — qty 1 (C4) — superseded in board revision 2, see next line
- [x] 220µF, ≥63V, low-ESR — qty 1 (C4, board revision 2: carries the motor PWM's ripple, up to ~2.5 A rms at the current cap against its 0.88 A rms rating, for seconds at most, which the rating's heating does not reach (README §7.2), and 50 V sat at D4's clamp voltage). Covered by the TME order: Nichicon `UPW1J221MPD` ×2, 220 µF 63 V low-impedance.
- [x] 220µF, ≥10V — qty 1 (C5) — superseded in board revision 2, see next line
- [x] 470µF, ≥10V — qty 1 (C5, above the LM2576's ~234 µF stability minimum). Covered by the TME order's capacitor stock: Samwha `RD1V477M10016BB` ×3, 470 µF 35 V, 10×16 mm, 5 mm pitch (the board footprint matches). General-purpose rather than low-ESR, which the LM2576 tolerates.
- [x] 2.2µF — qty 1 (C1). Must be X7R (or film): it sets the ~100 ms watchdog, and a Y5V/Z5U can lose most of its capacitance. Check the part in hand (TODO).
- [ ] 2.2µF ceramic, X7R, ≥50V, 5 mm pitch, body ≤3.5 mm thick — qty 1 (C1), order 2. Murata `RDER71H225K2M1H03A` (TME, in stock, 5.5×4×3.15 mm; the same series and body as C10). 50V, not 10V: a low-voltage X7R loses 20–40% of its capacitance at 5V bias, shortening the watchdog timeout toward the late-tick rule's ~55 ms need. The part on hand turned out to be a 2.2µF 50V aluminium electrolytic: too tall for under the devkit, polarised, and its leakage lengthens the watchdog timeout.
- [x] 100nF (0.1µF), ≥10V — qty 1 (C2)
- [x] 100nF (0.1µF) ceramic, ≥10V — qty 2 (C6, C7: U2/U3 decoupling, board revision 2). From the AliExpress ceramic assortment already on hand, same as C2/C3 — nothing to order.
- [x] 1nF — qty 1 (C3) — superseded in board revision 2, see next line
- [x] 47nF ceramic — qty 1 (C3, board revision 2: ~2 kHz sense bandwidth instead of ~80 kHz). From the ceramic assortment already on hand ("473" present).
- [x] 100nF (0.1µF) ceramic, ≥10V — qty 1 (C8: ADC input cap at ISENSE, board revision 2). From the ceramic assortment already on hand.
- [ ] 1µF ceramic, ≥63V (100V), X7R, 5 mm lead pitch, straight leads — qty 1 (C10: VSW to GND at Q5/D1, board revision 2). Murata `RDER72A105K2M1H03A` (TME, in stock, 5.5×4×3.15 mm). At 2.5 mm pitch this value is reel-only at TME, hence the 5 mm footprint.
- [x] 100nF (0.1µF) ceramic, ≥10V — qty 1 (C11: VSENSE filter). From the ceramic assortment already on hand: orange "104" discs, 2.5 mm leads bent out to 5 mm.
- [ ] 10nF ceramic, 100V, X7R, 5 mm pitch — qty 1 (C12, left unfitted: an EMI cap across the motor if bring-up needs one), order 10 (TME's multiple). SR Passives `CM-10N-X7R/100-T` (TME, ~$1.00 per 10): 5.08 mm leads, body up to 4.2×3.8 mm, so it overhangs the 2.5 mm-wide footprint outline by ~0.65 mm a side, harmlessly at C12's spot. Bought with this order because a lone part later costs more in shipping. No larger: Q5 charges it every PWM cycle (README §6.5).
- [x] 100nF (0.1µF) ceramic, ≥10V, 5 mm pitch — qty 1 (C9: Q1 collector decoupling, board revision 2). From the ceramic assortment already on hand: orange "104" discs, 2.5 mm leads bent out to 5 mm.

## Diodes

- [x] 1N4148, DO-35 — qty 2 (D2, D3)
- [x] SB560, DO-201AD axial — qty 1 (D1). Salvage from revision 1.
- [x] SB560, DO-201AD axial — qty 2 (D7 buck catch diode, D8 reverse-polarity, both new in board revision 2). On hand: 5 were ordered for revision 1, one is D1, which leaves 4.
- [ ] TVS, 36V bidirectional, `P6KE36CA` (DO-15 axial; a 1.5KE's DO-201 body does not fit the footprint) — qty 1 (D4), order 5. 30.8 V standoff over the 30 V unloaded rail.
- [ ] TVS, 6.8V bidirectional, `P6KE6.8CA` (DO-15 axial) — qty 1 (D9, across +5V), order 5. 5.8 V standoff over the 5.25 V maximum rail; meant to fail short if 29 V ever reaches +5V.
- [ ] Schottky, `BAT85` (DO-35 axial) — qty 1 (D10, U2's RCext to +5V, board revision 2), order 5.

## Fuse

- [x] Fuse, 500 mA fast-acting (F1, U5's input). Not needed: dropped from the design (README §6.5).

## Current sensor

- [x] ACS712ELCTR-05B, SOIC-8 — qty 1 (U4), order 3. Salvage from revision 1 (on its DIP adapter). Superseded: the motor runs at 3–3.5 A, too close to its ±5 A range (README §4.4); see next line.
- [ ] ACS712ELCTR-20A-T, SOIC-8 — qty 1 (U4), order 2 (one spare). TME; same pinout, 100 mV/A, ±20 A (README §4.4).
- [x] DIP-8 IC socket, 0.3"/7.62mm — qty 1, order 5. Not needed for U4: the SOIC-8 is soldered straight onto the board (README §6.5). Salvage from revision 1.
- [x] Machined-pin DIP-8 socket, 0.3"/7.62mm — qty 1 (U4). Not needed: a machined-pin socket won't take the adapter's square pins (TODO.md).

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

- [x] LM2576HVS-5.0/NOPB, TO-263-5 SMD — qty 1 (U5), 3 ordered (two fresh spares). Must be the true **HV** variant. Fit a new one from that order: the one salvaged from revision 1 ran there with no inductor and was hot-air reworked, so it is a bench spare only (TODO.md, assembly).

## Relays

- [x] Songle `SRD-05VDC-SL-C`, SPDT/Form-C, 5V coil — qty 2 (K1, K2). Fitted. The Omron `G5LE-1-5VDC` ordered from TME arrived as 12V-coil Sanyou parts in a G5LE-labelled bag (all four), and TME had no correct stock to replace them — check the coil voltage printed on the relay itself, not the bag.

## Board-side terminals

- [x] 2-position screw terminal, 2.54mm pitch — qty 6 (TB1-TB6, covered by the 8 ordered), order 8. Degson `DG308-2.54-02P-14-00A(H)`.

## Modules

- [x] ESP32-S3-DevKitC — qty 1 (U1). Row spacing 25.4mm (1"): confirmed, the unit seated in revision 1's headers.
- [x] 2× 2.54mm-pitch female header, 1×22 position (sockets U1) — covered by inventory.
- [x] 2× 2.54mm male-pin spacer strip, 1×22 (between the devkit and its sockets), if the measured header height leaves parts under the devkit short of clearance: README §6.5 budgets ~11 mm as 8.5 mm female header plus a 2.5 mm spacer. Measure first (TODO.md). Not needed: the headers in hand give 11.2 mm.

## Connectors (Molex Mini-Fit Jr., 4-circuit)

- [x] Receptacle housing, 4-circuit — Molex `39-01-2040` — qty 2
- [x] Plug housing, 4-circuit — Molex 5559-04P — qty 2
- [x] Female crimp terminal, 5556 series — qty 8
- [x] Male crimp terminal, 5558 series — qty 8

Also needed: crimp tool, wire for the two pigtails + coupler (20-22 AWG).

## PCB / CNC

- [ ] PCB, revision 2: 100×100 mm, 2-layer, from a fab (JLCPCB or similar), gerbers from `make fab` in `schematics/gen/`. Not yet ordered (see TODO.md for what to check first).
- [ ] 70×100mm copper-clad blank, double-sided, 1.5mm, pre-cut to size (no separate cutout pass, see mill.tcl) — only for a single-sided milled variant, which needs its own placement (TODO.md); not for the revision-2 fab board. ASIN `B07RFRVTGB` is a 150×100mm sheet, so it needs re-sourcing at this size.
- [ ] CNC V-bit, 1/8" shank, 15° — Genmitsu `70V15` (Amazon.nl `B07P99C2FH`) — milled variant only, as above
- [x] End mill set, 10pcs, 0.8-3mm, 1/8" shank — Genmitsu Nano Blue Coat (Amazon.nl `B07P7LGQJ6`) — ordered; originally for the (now-removed) cutout pass, repurposed as the single bit for drilling all hole diameters via circular toolpaths (see mill.tcl) - the 6 vias that were smaller than this set's 0.8mm minimum were widened to 0.8mm in the design instead of sourcing a separate small bit
- [x] DIP IC socket assortment, 66pcs, 6-28 pin — Amazon.nl `B0C442NFWC` (covers the DIP-8/14/16 sockets above). Not needed: sockets salvaged from revision 1.
- [ ] M3 hardware for corner mounting holes (H1-H4, 3.2mm NPTH) — hold off until enclosure is finalized

## Bench test load (preliminary, not on the board)

Dummy motor load and direction indicator for bring-up. Not settled.

- [x] Not bought: the measurements and the stall test use the desk itself (TODO.md). Halogen G4 bulb, 12V 10W — 10-pack (Amazon.nl, ~€6). About 14 Ω hot, 1.2 Ω cold, so calibrate the real V/I curve on the RD6006 before trusting any arrangement. Four in parallel: a stall stand-in for the current cap (not for a supply limit: the supply holds 29 V past 3.5 A, README §2.4). Two in series per direction branch for the indicator.
- [x] Not needed without the bulbs. SB560 — qty 2, series diode per indicator branch (two branches antiparallel across the motor terminals, so each lights for one direction only and both are dark in brake). Included in the order of 5 above.

## Not purchased (already exists / out of scope)

- PSU1, M1, SW1/SW2, D5/D6 — inside the existing motor housing/leg
- SW3/SW4 — the handset's rockers; J3/J4 — the existing cable connectors at the motor housing and handset
- Phase 2 parts (VL53L1X carrier + bracket) — not started
- Insurance footprints, left empty: R25/R26 (4k7) I2C pull-ups, R27/R28 (10k/20k) watchdog readback, C12 (bought, above, but not fitted), J5 (1x9 pin header). Values only if a bench finding calls for them (README §6.5).
