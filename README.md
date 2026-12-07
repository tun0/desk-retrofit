# Jysk Slangerup standing desk — smart drive retrofit

Reverse engineering notes, design decisions and firmware for replacing the
control of a **Jysk Slangerup** electric height-adjustable desk.

The original complaint: the up/down buttons switch the motor on at full
voltage, so the desk jolts into motion. The goal is soft start/stop under
programmatic control, with height presets as a later phase.

This document is the project's memory. It records not just the final design
but the measurements it rests on, the alternatives considered, and — deliberately —
the wrong turns, because several conclusions here are only correct in light of
an earlier mistake.

---

## 1. The desk as found

### 1.1 Documented facts

From the JYSK manual (rev. 1, 22.06.2022; item numbers 3601130, 3601131,
75668001, 75672001, C123681):

| Property | Value |
|---|---|
| Height range | 68–118 cm |
| Max load | 40 kg |
| Speed | ~25 mm/s, load dependent |
| Duty cycle | 10% at 50% max load, or 2 min continuous |
| Operation | Micro switches |
| Anti-collision | **Not listed** (JYSK's SVANEKE model does advertise it) |
| Manufacturer of record | 2-connect ApS, Ikast, Denmark |

Essentially nothing else is publicly documented. 2-connect is a furniture
trading and sourcing company rather than an electronics designer, so they are
the CE-responsible party and the parts are unbranded OEM. There is no control
box model number, no wiring diagram, no service manual, no aftermarket
replacement. The Machinery Directive technical file is only available to
national market-surveillance authorities, not the public.

**Conclusion: everything below was measured, not looked up.**

### 1.2 Physical layout

- **Single motor**, permanently attached to one leg, driving the second leg
  through a shaft. Both columns are mechanically locked together, so one
  position measurement is authoritative for the whole desk.
- **No separate control box.** The electronics — such as they are — live in
  the motor housing. Only two cables exist: PSU → motor housing, and a
  4-conductor cable between the motor housing and the handset.
- The handset enclosure contains two rocker microswitches and nothing else.

### 1.3 Power supply

Label reads:

```
Input:  AC 100-240V  50/60Hz  1.5A
Output: DC 29.0V  1.8A  52.2W
```

The 1.8 A rating turns out to be one of the most important numbers in the
project — see §2.4.

### 1.4 The 4-conductor cable

Terminals on the motor housing, left to right: **red, yellow, white, grey**.

| Conductor | Connects to |
|---|---|
| red | UP rocker only |
| yellow | both rockers |
| white | both rockers |
| grey | DOWN rocker only |

Two shared conductors, one unique conductor per rocker, three terminals per
rocker. That topology is the signature of **two SPDT changeover switches
sharing a common pair** — the minimal H-bridge you can build from two rockers.

### 1.5 The connector

**Molex Mini-Fit Jr., 4.20 mm pitch, 4 circuits, dual row (2x2).**

Identified by caliper, recorded here because the pitch is genuinely awkward to
measure on a moulded housing with recessed cavities, and a first attempt at
buying an extension cable got the wrong part.

Two measurements, and how they combine:

| Measurement | Value |
|---|---|
| Terminal centre-to-centre (pitch), approximate | ~4 mm |
| Outer edge to outer edge across two adjacent cavities | 7.7 mm |

The second is the reliable one — flat outside faces, a longer span, so a
smaller relative error. It equals **one pitch plus one cavity width**:

```
7.7 mm  =  4.2 (pitch)  +  3.5 (cavity)      → Mini-Fit Jr.   ✓
5.4 mm  =  3.0 (pitch)  +  2.4 (cavity)      → Micro-Fit 3.0  ✗
```

Micro-Fit was the initial guess — it is the usual choice for this class of
desk — but it cannot produce a 7.7 mm span. For reference, a Micro-Fit 3.0
dual-row 4-circuit part measures 9.65 mm along the row axis against 6.65 mm
for the 2-circuit version; the 3.00 mm difference is exactly one pitch.

Family identification by pitch, for future reference:

| Pitch | Family | Current/circuit |
|---|---|---|
| 2.00 mm | Milli-Grid | low |
| 2.50 mm | Nano-Fit | ~6.5 A |
| 3.00 mm | Micro-Fit 3.0 | 5.0 A |
| 3.50 mm | Ultra-Fit | ~9 A |
| **4.20 mm** | **Mini-Fit Jr.** | **9.0 A** |

9 A per circuit is wildly over-specified for 1.8 A — normal for a furniture
OEM buying whatever was cheap and available.

Quick sanity check without calipers: Mini-Fit Jr. *is* the ATX family. The
4-pin 12V CPU plug on any PC power supply is the same connector.

### 1.6 Pinout and polarity

Measured on the **5557 receptacle** — the half with the *movable* thumb latch,
holding female sockets. The 5559 plug has the fixed catch that latch grabs.

```
Receptacle (5557, female sockets, movable latch)
viewed INTO the mating face, latch uppermost:

        ─── latch ───
      ┌───────────────┐
      │  [ 1 ] [ 2 ]  │   motor pair
      │  [ 3 ] [ 4 ]  │   supply pair
      └───────────────┘

  1 = motor          3 = supply +
  2 = motor          4 = supply -
```

The plug, viewed into *its* mating face, is the left-right mirror of this.
Never carry a "left and right" description across from one half to the other.

> **This numbering matches Molex's own, confirmed against the real sales
> drawing (SD-5557-003, also cited in `NETLIST.md` for the symbol pin
> order).** Its "CIRCUIT SIZE LAYOUT" table shows circuits 1/2 in the row
> nearest the latch and 3/4 in the row away from it, viewed into the mating
> face with the latch uppermost — the identical reference frame and
> assignment used above. The housings themselves still carry no legible
> moulded numbers, so this was derived from the drawing's orientation
> reference, not read off the part; a pre-made cable assembly could still
> use different circuit numbers internally, so don't assume one matches
> without checking.

Even with the numbering confirmed, **mark the connector physically**: a
dab of paint or nail varnish on the MOT_A cavity. Then the
mark is the definition and no orientation reasoning is ever needed again. The
housings are polarised, so the box itself cannot be mated the wrong way round.

**Polarity, measured:**

| Applied | Result |
|---|---|
| 3→2 and 4→1 (circuit 2 positive) | **UP** |
| 3→1 and 4→2 (circuit 1 positive) | **DOWN** |

**Naming convention (since board revision 2):** the motor nets are
**MOT_1** and **MOT_2**, named by connector circuit, and the board is
direction-neutral. The polarity table above is what `desk.yaml` is configured
from: circuit 2 positive = UP, so the relay that pulls MOT_1 to return (K1)
is `relay_up:`.

Before revision 2 the nets were named by function: **MOT_A** was "the
conductor that must be positive to raise" (= circuit 2) and **MOT_B** was
circuit 1, on the reasoning that this made the schematic correct by
construction. It didn't: the drawing still had to put MOT_A on a numbered
pin, and it put it on pin 1. Since every direction-dependent part (relays,
rockers, current sense) can be swapped in firmware config, naming by pin
removes that class of mistake instead. Older text below that says MOT_A
means circuit 2.

**On wire colours — not needed.** The colours in §1.4 did one job: deriving
the rocker topology. Everything downstream works in circuit numbers, because
the box mates with connectors rather than cutting into the cable, so a
conductor's colour mid-run never comes up. The connector end also carries a
moulded protector sleeve, so the colours are not visible there anyway.

For the record, the mapping is *predicted* but unconfirmed: red is the UP
rocker's common and the rockers rest on NC → V+ (§2.4), so red goes negative
while raising, making **red = circuit 1 (MOT_B)** and **grey = circuit 2
(MOT_A)**. If it is ever wanted, it can be had without opening the handset:
the colours are visible at the motor housing terminals, so continuity from a
housing terminal to a connector pin gives the mapping with the cable still
installed.

**The self-made handset extension cord** (Mini-Fit Jr. both ends, from
the move of the handset to the other side of the desk) is the source of
the board's J1/J2 pigtails, and its colours are its own:

| Circuit | Colour | How established |
|---|---|---|
| 1 (motor, positive lowers) | yellow | measured: desk at the top stop, diode mode, red probe on yellow reads ~0.6 V |
| 2 (motor, positive raises) | white | measured: desk at the bottom stop, diode mode, red probe on white reads ~0.6 V |
| 3 (supply +) | **black** | measured, DC volts |
| 4 (supply −) | **red** | measured, DC volts |

Red is minus. Re-pinning to fix that failed (the terminals would not
release), so the pigtail wires are labelled by circuit number instead.
Don't trust the colour on this cord.

**Re-identification recipe.** The numbering is a convenience, not a
dependency — every fact above is re-measurable in about five minutes with
nothing but a multimeter:

| Step | Measurement | Tells you |
|---|---|---|
| 1 | ~2.5 Ω across a pair | that pair is the motor winding |
| 2 | ~29 V across the other pair (powered) | supply pair; DC volts gives + and − |
| 3 | Park at the **bottom** stop, diode mode across the motor pair | the conductor reading ~0.6 V with the **red** probe on it is **MOT_A** (positive raises) |

Step 3 works because at the bottom stop the limit switch is open and its
bypass diode passes only the escape direction, which is up.

---

## 2. Measurements and what each proved

Every measurement below was taken with mains disconnected unless noted.

### 2.1 Which pair is which

With the handset assembly disconnected:

- ~**30 V** across one pair → these are the supply rails, routed up to the handset.
- ~**2.5 Ω** across the other pair → this is the motor winding, routed up and back.

A relay coil at 29 V would read hundreds of ohms to low kilohms. 2.5 Ω can
only be a winding. **This proved the rockers carry full motor current and that
no controller exists anywhere in the desk.**

### 2.2 Isolation

- Supply negative to either winding terminal: **< 1 V**, and **open** on the
  resistance range.
- All conductor combinations open except the 2.5 Ω winding pair.

This ruled out either winding end being permanently tied to a rail — which
would have shorted the supply on the first press of a naive H-bridge retrofit.

### 2.3 End stops

Diode mode across the winding pair, measured at the motor-side terminals:

| Position | Reading |
|---|---|
| Mid-travel | near zero both directions (the winding) |
| Bottom stop | **0.6 V one way, OL the other** |
| Top stop | same behaviour, mirrored |

This identifies **diode-bypassed limit switches** — a normally-closed
microswitch at each end of travel with a diode across it, in **series** with
the winding. At a limit the switch opens: one polarity is blocked entirely,
the other passes through the bypass diode so the desk can drive away from the
stop. Two switches, two diodes, still only two conductors down the leg.

Consequences:
- The desk cannot be driven past either extreme, in hardware, regardless of
  firmware. This is inherited for free by any retrofit.
- Homing is clean: drive down until current collapses to zero. That is the
  switch opening at a repeatable mechanical position.

### 2.4 Rest state and current

With both rockers in neutral, **three of the four contacts read shorted**, to
the **positive** rail. Both rockers sit on their NC contacts, tying both
winding ends to V+. That is dynamic braking, and it explains why the desk
stops as abruptly as it starts.

Locked-rotor current would be 29 V ÷ 2.5 Ω ≈ **11.6 A** — but the supply is
rated 1.8 A. The PSU current-limits long before the winding sees anything like
that. Practical consequences:

- The supply is already acting as the current limiter and, incidentally, as
  the collision protection. Jam the desk and it drops into limit and stalls
  rather than drawing 12 A.
- **Do not casually fit a bigger PSU.** That current limit is load-bearing
  safety on a frame with no other protection, and the motor's thermal rating
  was chosen around it.
- A sanity check supports this: lifting ~60 kg at 25 mm/s is ~15 W mechanical,
  which through a spindle drive lands near 40–50 W electrical. The desk runs
  close to the supply limit under load, which is exactly what the manual's
  "speed depends on load" is describing.

### 2.5 The as-found circuit

```
SW3 (UP rocker, SPDT):
    NC ── V+
    NO ── V−
    COM ── [LIM_top ∥ D_down] ──┐
                                 │
                                (M)
                                 │
SW4 (DOWN rocker, SPDT):         │
    NC ── V+                     │
    NO ── V−                     │
    COM ── [LIM_bot ∥ D_up] ─────┘
```

At rest both rockers sit on NC (→ V+), tying both winding ends to the
positive rail — that's the brake state. Pressing a rocker moves its COM
to NO (→ V−) instead, which is what drives the motor.

Not kept as a separate schematic file — this circuit is fully captured by
the measurements above and the diagram, and the stock wiring is unmodified
in the chosen design (§4).

---

## 3. Design evolution

Four designs were considered in sequence:

| | Design | Outcome |
|---|---|---|
| 3.1 | ESP32 + integrated H-bridge IC | rejected on voltage headroom |
| 3.2 | Relay direction + low-side FET PWM | adopted as the drive topology |
| 3.3 | In-line interceptor with 3-pole transfer relay and automatic fallback | good design, dropped as over-complex |
| 3.4 | **Simple in-line drive** | **chosen** |

> Why each of the first three lost, and what would be worth keeping if any
> were revived, is in **`APPENDIX.md` §5**. Several were reasonable at the time
> and became obsolete only when a later measurement changed the picture.

### 3.4 Simple in-line drive — **CHOSEN**

Same in-line position, no transfer relay, no automatic fallback. The board
owns the winding permanently. Reverting is physical:

```
motor — box — handset      becomes      motor — handset
```

39 components instead of 51. Dropping the transfer also deleted the clamp
diodes: with no transfer relay, 29 V can never appear on the handset
conductors, so there is no transition window to protect against.

---

## 4. The chosen design

Schematic: `desk.kicad_sch` / `.pdf`.

### 4.1 Topology

```
PSU 29V ────────┬── VSW rail
                │
                ├── buck ── +5V ── ESP32
                │
         [K1]───┴────[K2]        two SPDT relays, NC→VSW, NO→MRET
          │           │
          └─ winding ─┘      via limit switches in the leg
                │
              MRET ──[Q5]── GND    low-side PWM
                │
              [D1] freewheel to VSW
```

### 4.2 Relay truth table

`MOT_1`/`MOT_2` = circuits 1/2 (§1.6). UP/DOWN below assume the measured
polarity; the board itself doesn't care, the mapping lives in `desk.yaml`.

| K1 | K2 | Result |
|---|---|---|
| off | off | both winding ends on VSW → **brake** (matches OEM rest state, and is the boot state) |
| **on** | off | MOT_1 to return, MOT_2 stays positive → **UP** |
| off | **on** | MOT_2 to return, MOT_1 stays positive → **DOWN** |
| on | on | both ends on MRET → coast if Q5 off, brake to ground if on |

No combination shorts the supply.

The signal chain therefore runs `DIR_A → U3 → Q3 → K1 = up` and
`DIR_B → U3 → Q4 → K2 = down` (same chip, different gate units - see
NETLIST.md), which is what `relay_up:` and `relay_down:` in
`desk.yaml` are wired to. The current sensor sits in the K2 (MOT_2) leg
(it was in K1's until revision 2, moved to remove two wire crossings); either
leg works, since it only needs to be inside the freewheel loop, and the
firmware compares the current's magnitude, not its sign.

### 4.3 The handset

Permanently removed from the motor circuit. The board feeds it **3.3 V** and
reads the rockers as dry contacts — high at rest through the OEM NC contact,
low when pressed. Same cable, same connectors, different job. The tactile
up/down survives alongside the screen.

### 4.4 Current sensing

An **ACS712ELCTR-05B** sits in the motor leg, *not* in the FET return (switched
from the ACS724-5AB this design used earlier — see §6.5/§6.6; same Hall-effect
family, pin-identical, chosen for real stock availability). With low-side
chopping the FET only carries current during the on-time; freewheel current
bypasses it entirely, so a low-side shunt would read a chopped fraction and
need synchronous sampling. In the motor leg the sensor is inside the freewheel
loop and reads true motor current continuously.

Its output is centred at 2.5 V, 185 mV/A (Allegro's own datasheet figure for
this exact part), reaching ~3.4 V at the full ±5 A range - over a comfortable
ADC margin, so R1/R2 (10k/20k) divide it down to a ~2.3 V max. **ISENSE must
be on ADC1** — ADC2 is unusable while WiFi is active.

### 4.5 Failsafe layer

- **Boot state.** R8/R9/R10 hold all three drive lines at "off" before firmware
  runs. These *must* sit on non-strapping GPIOs — on the classic ESP32 avoid
  GPIO0, 2, 12 and 15, since a pull resistor there fights the bootloader and
  GPIO12 pulled high selects the wrong flash voltage. The S3's strapping set
  differs; the principle holds.
- **Watchdog.** A 74HCT123 retriggerable monostable (~100 ms; §5 item 14 for
  why not the 250 ms and the HC parts this said before) gates all three
  drive lines through a 74HCT08. The ESP32 must keep kicking it. This sits
  **downstream of the MCU** deliberately: LEDC PWM keeps running in hardware
  after a firmware hang, so stopping PWM in software is not a safety measure.
- **Sequencing.** Relays change state only with Q5 off and current decayed
  (~50 ms). Switching contacts under a couple of amps of inductive DC is how
  relays weld, and a welded direction relay on a desk is a genuinely bad
  failure. On a watchdog trip this holds automatically: Q5 turns off in
  microseconds while relays take milliseconds to release.
- **Coast is safe.** Loss of drive leaves the desk where it is, because the
  spindle is self-locking. This is why the stock desk isn't dangerous despite
  having no electronics at all.
- **Duty cycle.** Enforce the manual's 10% / 2-minute limit in firmware.
  Thermal damage is the boring failure mode.
- **Travel timeout.** Full range is 500 mm at 25 mm/s, so anything over ~25 s
  of continuous drive is a fault.

---

## 5. Corrections made along the way

Recorded because several later conclusions only make sense in light of these.

1. **"No anti-collision implies no current sensing."** Too quick. If the desk
   had used stall detection at the end stops, it would have needed current
   sensing after all. Resolved by finding passive diode-bypassed limit
   switches — but the inference was unsound until then.
2. **Predicted the wrong diode-test result.** Expected "winding one way, diode
   the other". Wrong: the switch and its bypass sit in *series* with the
   winding, so at a limit one polarity is blocked entirely. The measured
   0.6 V / OL is what the series arrangement predicts.
3. **Recommended BTS7960 / VNH5019 on current headroom alone.** Both are out
   of voltage spec at 29 V (BTS7960: 5.5–27.5 V; VNH5019: 5.5–24 V). They
   survive 40 V+ as absolute maximum, but "probably fine" is not what should
   be holding up a desk.
4. **"Size the bridge for 12 A stall."** Wrong — the PSU current-limits at
   1.8 A, so the winding never sees locked-rotor current. This also reframed
   the supply as the existing collision protection.
5. **"Losing brake removes protection."** Overstated, and inconsistent with
   the self-locking spindle noted elsewhere. The brake does stop-precision
   work, not safety work.
6. **Wired NC to V− in the first `desk_original` schematic.** The measurement
   (three contacts shorted, to the positive rail) says NC → V+. Caught only
   when the netlist was rendered as a connectivity graph; the written note and
   the drawing had disagreed silently.
7. **Ran literal power rails across the schematic sheet.** Intended to remove
   "islands"; produced a picket fence of metre-long ground verticals instead.
   Local GND and rail symbols are the conventional idiom precisely because
   they avoid this. The real problem was that *signals* were labelled rather
   than wired.
8. **Planned an "ESP32 devkit + display" (CYD).** This board lives under the
   desk, not somewhere a display is ever seen, so U1 is a bare
   ESP32-S3-DevKitC instead. A display, if ever wanted, would be a separate
   peripheral mounted on the desk itself, not part of this board.
9. **Specified Q5 as IRLB8721.** Caught by an external review, not by this
   project's own process — the schematic still had it after the part was
   supposedly already swapped. IRLB8721's 30 V VDSS doesn't clear the 29–30 V
   rail once flyback clamping is accounted for; fixed to IRLZ44N (55 V). See
   §6.2.
10. **Assumed hand-wired perfboard was the assembly plan.** Reasoning at the
    time: this design is all through-hole specifically because there's no
    reflow equipment, and a fab-house PCB order felt like overkill for a
    one-off — so point-to-point perfboard wiring, guided by a generated
    wiring table, looked like the natural fit. Reversed once that wiring
    table turned out to need far more jumpers than expected, concentrated
    around locally dense ICs rather than anything structural — a strong
    signal that hand-wiring reliability, not layout, was the actual risk.
    A real 2-layer board (still hand-soldered, still through-hole — see
    §6.5) routes those same nets with zero jumpers once an autorouter can
    place traces on both layers, so it was worth doing even without a
    fab-house order: milled at home from a standard 70×100mm pre-cut
    copper-clad blank instead of ordered or hand-wired. See
    `schematics/desk.kicad_pcb` and its commit history for the design
    itself.
11. **Rejected pcb2gcode on hearsay, never actually tested it.** An earlier
    session ruled it out from other people's reported experiences and
    settled on FlatCAM instead (`schematics/gen/mill.tcl`). Building
    increasingly rigorous isolation-milling verification tooling
    (`verify_isolation.py`) around FlatCAM's output eventually surfaced
    three distinct, confirmed FlatCAM `isolate()` bugs on this board's
    ground-pour-heavy layout — including one (a G-code path-ordering
    detour that silently skips a short loop-closing segment) that isn't
    patchable in general. Trying pcb2gcode directly (after working around
    a stale AUR package — see APPENDIX §7) found it isolates this board
    measurably more completely, with no equivalent defect found. The
    milling pipeline defaulted to pcb2gcode (`make mill`) for a while; the
    FlatCAM pipeline stayed in the repo as an explicit fallback
    (`make mill-flatcam`) since pcb2gcode needed a from-source build. See
    APPENDIX §7 for the full technical investigation.
12. **Assumed a third-party isolation-routing tool was necessary at all.**
    Trying pcb2gcode's own `--voronoi` mode (to clean up some harmless but
    untidy leftover copper) surfaced two more real bugs - one of them an
    actual short, not just cosmetic. That's five confirmed bugs across two
    independent tools' internal polygon-offset algorithms, and zero in
    KiCad's own zone fill. `schematics/gen/custom_isolate.py` generates the
    isolation toolpath directly from that same already-correct KiCad
    boundary (the SVG render `verify_isolation.py` already trusted as
    ground truth) using Shapely/GEOS - a mature, heavily-used library
    specifically because robust polygon offsetting is hard to get right,
    which is exactly where FlatCAM and pcb2gcode's own implementations kept
    failing. Extensive spot-checking (all four mounting holes, a full
    header row, several vias and a thermal-relief pad) found no bugs in it.
    Now the default `make mill`; pcb2gcode and FlatCAM both stay as
    explicit fallbacks (`make mill-pcb2gcode`, `make mill-flatcam`). See
    APPENDIX §7.2 for the full investigation.
13. **`island_removal_mode=Never` on both GND pours, inherited unchanged
    into the fab-manufacture exploration.** That setting was deliberate for
    milling (cheaper to leave a disconnected fill fragment as solid copper
    than carve bare board around it for no electrical reason) -
    `schematics/gen/reroute_pcb.py`'s own comment says so. It has no reason
    to survive on `pcb-fab-redesign`: a fab house's etch cost doesn't
    depend on how much copper is removed, so those fragments were just
    isolated, non-functional copper labelled GND without being connected to
    it. Flipped to `Always` and refilled; DRC unaffected (same 20
    pre-existing silkscreen warnings, nothing copper-related).

This branch exists to explore manufacturing the board at a fab house
instead of hand-milling it, after the milling investigation above (and the
calibration coupons in `schematics/gen/feedrate_stresstest.py` /
`tracknet_stresstest.py`) made clear how much of the schedule and risk
budget the milling step was consuming. Going to a fab removes that risk
entirely - the design's actual DRC clearance (0.4mm, `desk.kicad_pro`) is
already well inside any commercial 2-layer fab's capability (≤0.15mm is
routine), so no design-rule loosening is needed, and it frees up decisions
that were previously constrained by the mill/jig process: the ground pour
can stay (or even improve, now that isolated fragments are gone), and
component/connector placement (e.g. screw-terminal orientation) is no
longer constrained by hand-mill registration. Main trade-off: cost and
lead time (small-batch 2-layer boards are cheap, but typically a ~5-board
MOQ and 1-2 weeks) replace milling's slow-but-immediate turnaround. No
decision has been made yet - this is why it's a branch, not a change to
the chosen design in §4.

14. **Ordered the fab board without ever checking the schematic against a
    datasheet, or the PCB against the schematic.** The first fab board was
    assembled and powered before any of this was found; C5 reading ~1 V
    was the first symptom. A full check then found five independent
    faults, each of which alone stops the board working. All are fixed in
    `sch.py`; the PCB has not been re-laid-out yet (see `TODO.md`).

    - *The buck had no inductor and no catch diode.* U5's OUT pin was
      treated as a regulated 5 V output and wired straight to +5V, FB and
      C5. It is the switch node. The symbol's pin is even named "OUT", and
      `symbols.py` overrode its type to "power output" to silence ERC's
      undriven-rail error - silencing the one check that was pointing at
      the problem. Fixed: L1 (330 µH) in series, D7 (SB560) to ground.
    - *The motor rail was not connected to the supply.* The input side
      (TB5, D4, C4, U5 VIN) was wired literally and later given a
      `+29V_RAW` label; the relays and D1 used `VSW` power flags. Two
      names, two nets. `NETLIST.md` recorded this as "a separate, unnamed
      net (same potential ...)" - the netlist was read, the conclusion
      drawn from it was wrong. Fixed: one net, `VSW`, as §4 always said.
    - *Q3/Q4 used a G-D-S symbol.* True for the IRLZ44N's TO-220, not for
      a 2N7000, which is S-G-D. The gate signal landed on the source leg.
      Fixed: `Q_NMOS_SGD`.
    - *U2's Cext and RCext pins were tied together.* The comment said
      "per the 74HC123 R/C timing configuration"; the datasheet puts the
      capacitor between the two pins, with Cext grounded. Fixed. This is
      the watchdog (hard invariant 1), and it was never bench-tested.
    - *42 of the ESP32 header's 44 pads had no net on the PCB.* The
      schematic was right. Commit `64b1753` refreshed U1's footprint to
      fix its courtyard, which dropped the pad nets; the re-route that
      followed then had nothing to route and DRC, run without schematic
      parity, stayed clean. Only SDA/SCL were re-attached, later.

    Smaller things fixed in the same pass: U2/U3 are now 74HCT (a 74HC at
    5 V wants 3.15 V for a high; a 3V3 GPIO does not guarantee that), the
    unused inputs of both are grounded, and the watchdog timeout is taken
    as the ~100 ms that 100k/2u2 actually gives (0.45·R·C for TI/Nexperia
    parts) rather than the 250 ms that was assumed. (The schematic value
    is plain "74HCT123"; the timeout lives here and in R7/C1, not in a
    part label.) 100 ms is kept: the
    loop kicks at 200 Hz, and a shorter timeout is the safer direction.

    U2 and U3 also had no decoupling at all — the only 100n on +5V was
    the ACS712's C2. C6/C7 (100n ceramic, one per chip, at its VCC pin)
    were added: the relay coils and the 52 kHz buck share that rail, and
    a supply glitch on the 74HCT123 can cut a watchdog pulse short.

    D4 was first left as a P6KE33CA: its rated standoff (28.2 V) is
    under the 29 V rail, though its minimum breakdown (31.4 V) is above
    it. Changed to a P6KE36CA (same footprint) after the independent
    review below, since nothing was gained by keeping the thin margin.

    An independent review of revision 2 (a fresh model given only the
    schematic, firmware and a functional spec, not this README) found no
    board-killing fault, but these, now fixed in the schematic:

    - `MOT_A` was on J2/J3 pin 1 while the sheet's own polarity note
      (and §1.6) puts it on circuit 2, which is Molex pin 2. The old
      generator comment called the pin order "provisional, relabel at
      bring-up", but J2/J3 are crimped to a fixed numbering, so a pigtail
      built as drawn would have run the desk backwards. Now pin 2;
      TB4's order (free, pigtailed) follows.
    - C5 220 µF was below the LM2576 output-cap stability minimum
      (TI: 13,300 × VIN(max) / (VOUT × L) ≈ 234 µF at 29 V / 330 µH),
      before tolerance. Now 470 µF low-ESR.
    - Q5's gate had no bleed resistor; the BC337/BC327 follower leaves it
      about one Vbe up when off. R13 (10k) gate to source.
    - `KICK` floats while the ESP32 is in reset, so noise could retrigger
      U2 and keep `/WDOG` high. Boot safety still held through R8–R10,
      but that was the only layer. R12 (100k) to GND.
    - Stale sheet notes named U5/Q1/R1-R2-R6 for what are U4/Q5/R8-R10.

    Follow-up, same revision: the board was made direction-neutral
    (nets `MOT_1`/`MOT_2` by circuit, `SW_A`/`SW_B` for the rockers, relay
    values are the part number, and the leg's end stops and the handset's
    rockers are no longer labelled top/bottom or up/down) because the review's polarity finding
    showed direction-named nets add a failure mode without protecting
    anything: every direction-dependent part is swappable in
    `desk.yaml`. That left the supply pair as the only wiring whose
    polarity matters, and nothing protected it: a reversed pigtail put
    −29 V on every rail through Q5's body diode and D1. D8 (SB560, the
    part already used for D1/D7) now sits in series after TB5, about
    0.45 V / 0.8 W at 1.8 A; its anode side is the new `VIN` net. A
    P-FET ideal diode would lose less but needs a gate clamp at 29 V
    (Vgs max is 20 V) and two more parts.

    It also found firmware faults (signed current treated as unsigned,
    stop ramp always from 100 %, relays released in the same tick PWM
    reaches 0); those are firmware work, tracked separately. Raised but
    not acted on: the buck shares the rail the PSU collapses on a stall,
    so a stall browns out the ESP32 (safe, loses position), and the
    watchdog does not latch, so drive returns if kicks resume.

    A second independent review, on the direction-neutral sheet, found
    nothing board-killing and four cheap fixes, all applied:

    - **DIR_B moved GPIO40 → GPIO41.** Espressif's schematic checklist
      lists the pads the ROM drives in USB-OTG download boot: MTDO
      (GPIO40) is driven high, which R9 (a pull-down) cannot hold, so K2
      could pull in during that boot. Q5 stays off, so the motor would
      not move, but requirement "drive lines off through boot" fails.
      MTDI (GPIO41) stays an input there, and the SCL move had freed it.
      The checklist gives no duration, so whether this happens on every
      reset or only when that boot mode is entered is not known; the
      move makes it moot. GPIO39/42 (DIR_A, PWM) are inputs in that table.
      (GPIO39 later turned out to have an internal pull-up from reset,
      which this table does not show; DIR_A moved to GPIO5, §6.5.)
    - **C3 1n → 47n, plus C8 100n at GPIO2.** 1n on U4's FILTER left
      ~80 kHz of bandwidth, so sensor noise and 20 kHz PWM ripple reached
      an ADC the firmware reads one sample at a time for end stops. 47n
      with U4's internal ~1.7k is ~2 kHz; C8 is the ADC's sample-and-hold
      reservoir behind the 6.7k divider, ~240 Hz, still settled well
      inside one 5 ms loop.
    - **C4 → 63 V low-ESR.** It carries about 2 A rms of ripple during
      ramps, and its 50 V rating sat at D4's clamp voltage.
    - **Sheet note corrected.** It said contacts are "cold-switched even
      in a fault" and that loss of drive is coast. On a watchdog trip the
      supply current is gone, but the relays still open onto the motor's
      back-EMF; and with both relays off the motor is braked, not coasting.

    Not acted on: a stall still collapses the shared rail and browns out
    the buck (this review rated it functional, the first marginal); a
    hold-up diode and bulk cap for U5 would fix it but is a design
    decision. Its firmware findings are firmware work, handled separately.

    **Decided: the stall brownout is accepted, not engineered out.** At
    first it looked like a hold-up stage needed sizing, which in turn
    needed a measurement of how the PSU limits (constant current,
    foldback, hiccup or latch). That measurement only matters if the
    board has to ride through a stall, and it doesn't: the brownout is
    a safe, self-limiting stop. Reasoning (inferred, not measured):

    - Stall: VSW drops to about 1.8 A × 2.5 Ω + D8 ≈ 5 V, under U5's
      dropout. The ESP32 resets, R8–R10 hold the drive lines low, Q5
      turns off and the relays drop out to brake. The rail recovers and
      the firmware boots into `IDLE`; nothing restarts the motor until a
      new command arrives, so there is no reboot loop. The outcome is
      "stop", which is what a collision wants. The stock desk does
      worse: it sits in current limit until the rocker is released.
    - Cost: a few seconds of reboot (the desk briefly unavailable in
      Home Assistant). Position is not lost, because the firmware no
      longer dead-reckons one (§7.3).
    - The firmware's own stall rule (§7.2: current pinned at the limit
      for `stall_ms`) probably never fires on a hard stall, since the
      rail collapses first. It still covers a soft one, where the motor
      slows into the limit without the rail falling below dropout.
    - Two invariants are bent only in this fault: the relays open with
      current still flowing, but onto a rail already near 5 V; and U2/U3
      run below their 4.5 V minimum, but Q5's gate drive collapses with
      the same rail, so nothing they do can drive the motor.
    - If the PSU turns out to latch off rather than limit, the desk
      needs a power cycle after a stall, as the stock desk would.
    - Normal starts do not brown out. The PWM stage acts as a buck, so at
      low duty the motor can draw more than 1.8 A without the PSU
      limiting; a blocked rotor only reaches the 52 W limit above about
      40 % duty ((0.39 × 29 V)² / 2.5 Ω ≈ 52 W). Under heavy load
      while running (§2.4: the desk runs near the limit) back-EMF keeps
      VSW far above U5's ~7 V dropout.

    Verified at bring-up instead (step 5, a deliberate stall with the
    real board): the desk stops, the ESP32 reboots once and comes up
    idle, and the relays don't chatter.

    USB plugged in while the board is powered needs nothing either: the
    DevKitC-1 v1.1 schematic (Espressif, 2022-11-30) feeds its 5V header
    pin from each USB VBUS through its own 1N5819 Schottky, so the
    board's buck can't push into a PC's port. The other way, USB alone
    runs `+5V` at about 4.7 V (logic, U4, relay coils), with no motor
    supply, so nothing can move. That schematic is Espressif's own board.
    The unit on hand is a clone: two USB-C ports, an AMS1117-3.3 instead
    of the SGM2212, three SMD diodes beside the ports, and the header
    pinout matches (pin 21 "5Vin"). The seller's schematic for this
    layout (not checked against the unit: it shows a CJ6107 regulator
    where the unit has a 1117) puts a diode in each USB VBUS *and* one
    in the 5Vin pin, all feeding the devkit's own 5 V rail:

    - D1: CH343 USB port VBUS → devkit 5 V.
    - D2: native USB port VBUS → devkit 5 V, bypassed by the "USB-OTG"
      jumper (bottom), so the board can power an OTG device.
    - D3: header pin 21 → devkit 5 V, bypassed by the "IN-OUT" jumper
      (top, by pin 21), so the pin can also output USB 5 V.
    - "RGB" jumper: GPIO48 → the WS2812's data in. Open, the LED is
      disconnected.

    All three jumpers are open on the unit on hand. **Leave IN-OUT and
    USB-OTG open**: bridged, the buck drives a USB port's VBUS. With D3
    in place, USB alone powers only the devkit, not this board's `+5V`,
    and the devkit runs about 0.3 V below `+5V` (fine for the 1117).
    D3 is measured present: diode mode, pin 21 (red) to the 1117's
    input pin reads 0.3 V, open reversed. So IN-OUT is open and the
    seller's schematic is right on this point.

    U1's footprint outline and courtyard follow the seller's dimension
    drawing for this layout, not a measurement: board 27.94 × 57.15 mm
    (pins 1.905 mm in from each end), 63.39 mm with the module's antenna
    overhang past the pin-1 end, the module taken as an 18 mm WROOM-1.
    The USB-C sockets stick out a fraction of a millimetre past the other
    end (seen on the unit), so the courtyard allows 1 mm there. The
    previous courtyard was an estimate (antenna ~7 mm, USB ~2.5 mm).

    What would have caught each: `kicad-cli pcb drc --schematic-parity`
    for the header, and reading each IC's datasheet application circuit
    against the drawn one for the other four. Neither needs hardware.
15. **Set the stall threshold above the supply's own limit.** The first
    firmware tripped "obstruction" at an absolute 2.2 A, checked only in
    `RUNNING`. At full duty motor current *is* supply current, which the PSU
    caps at 1.8 A (correction 4 above), so that threshold could never be
    reached: the firmware had no working collision check, only the 25 s
    travel timeout. Extending the same check into `RAMPING` would have been
    worse, not better: at low duty, motor current legitimately exceeds supply
    current (APPENDIX §1.2), so a normal start under load would trip it.
    Replaced with "current pinned near the supply limit for a sustained
    period" — see §7.2.
16. **Treated the current reading as unsigned.** U4 sits in the motor leg
    (§4.4), so its output reverses with direction, and `read_current_()`
    returns that signed value. The first firmware compared it directly
    against the limit-switch threshold (`< 0.10 A`), so every DOWN move
    read as "limit reached" on its first `RUNNING` tick. All thresholds now
    compare magnitudes. The telemetry stays signed, since the sign shows
    direction.

---

## 6. Bill of materials

Rough EUR incl. BTW, Netherlands. Prices are budgeting figures, not quotes.

| Item | Note | Cost |
|---|---|---|
| ESP32-S3-DevKitC | bare devkit, no display — see §5 | €5–15 |
| 2x SRD-05VDC-SL-C relay | bare relay, not a driver-included module — this design drives the coil directly, see NETLIST.md Drive section | €3–5 |
| 2x 2N7000 MOSFET | relay coil drivers (Q3/Q4), TO-92 — through-hole | €1–2 |
| IRLZ44N MOSFET | logic-level, 55V — see §6.2 | €1–2 |
| BC337 + BC327 | discrete gate driver push-pull — see §6.2 | €1–2 |
| 74HCT123 + 74HCT08 | watchdog and gating. HCT, not HC: 3V3 inputs at a 5V supply — §5 item 14 | €1–3 |
| 2x SB560 Schottky | motor freewheel (D1) and buck catch diode (D7) | <€1 |
| 330 µH power inductor | L1, buck. Through-hole toroid or drum core, rated ≥ 1 A. Not an axial colour-ring choke. TI's requirement is 1.15 × I_load at 52 kHz, and `+5V` draws about 0.4 A (devkit with WiFi, one relay coil, U4), so 1 A is over 2× margin. A 3.5 A figure circulated for a while, unrecorded. It would mean not saturating up to U5's switch current limit in a short or at hot-plug, which the datasheet does not ask for and its own listed parts don't meet. Chosen: Ferrocore `DPT330A3` (TME; datasheet `dpt_b.pdf`: vertical toroid, two flying leads, 3 A max, 0.19 Ω max, ±20 %, ⌀16.5 × 9 mm max; ~30 mW copper loss at 0.4 A). `DPT330A1` (1 A, 0.44 Ω, ⌀15.5 × 8.5 mm) also meets the requirement; the A3 costs 1 mm of diameter for 3× the margin, which also covers most of the short/hot-plug case the 3.5 A figure was about. The datasheet defines neither what limits the rated current nor a lead pitch. The leads are bare wire off the winding, so the footprint sets the pitch and the leads are formed to it. The Fastron `09HVP-331K-50` (1.28 A) was preferred but had no stock and a 500 MOQ | €1–3 |
| 2x 1N4148 | relay coil flyback diodes (D2/D3), DO-35 | <€1 |
| ACS712ELCTR-05B (bare) + SOIC-8→DIP-8 adapter | bidirectional, 5A — see §4.4/§6.5; switched from the ACS724xLCTR-05AB this design used earlier for real stock availability (pin-identical, see §6.6); the Pololu carrier is dropped either way, its 2 caps (C2/C3) now on the main board instead; or 10 mΩ shunt + INA240, similar cost | €2–5 |
| LM2576HVS-5.0 buck | **must** be the true HV variant (60V input) — see §6.1/§6.5; SMD (TO-263-5), not the THT part this design used earlier, which proved unsourceable at hobbyist quantities | €6–9 |
| TVS 33 V bidirectional | D4 — no fuse fitted, see §6.1 | <€1 |
| Passives | resistors, caps | €4–8 |
| 4x 2-position screw terminal | 2.54mm pitch, board-side termination (TB1, TB2, TB4, TB5) — see §6.4. Degson `DG308-2.54-02P-14-00A(H)`: 6 A (UL) / 8 A (IEC), so TB4/TB5 at 1.8 A are fine. Clamping range 0.5–1 mm²; thinner pigtail wire needs a ferrule or a folded-back end | €2–4 |
| Mini-Fit Jr. housings + terminals | 2 mating pairs, each now on a short pigtail off the board rather than a board-mount connector — see §6.4 | €3–6 |
| PCB, 70×92mm 2-layer, fab-ordered (revision 2) | a 70×100mm blank only for the milled variant, which is not laid out yet — see §6.5 | €5–10 |
| **Total** | | **€25–100** |

Phase 2 adds ~€15–25 for a VL53L1X carrier and bracket. Sourcing detail
below (§6.6).

### 6.1 Voltage, not current, is the constraint

The rail is 29 V nominal, 30 V unloaded. Anything in the motor path or the
buck input needs headroom above that. Common traps:

- BTS7960 / IBT-2: spec'd 5.5–27.5 V. Out of spec.
- VNH5019: 5.5–24 V. Out of spec.
- MP1584 / Mini-360 buck modules: top out ~28 V. Marginal at best.

No fuse is fitted (there was one in early drafts, `F1`). The wall supply
already current-limits at 1.8 A — that limit is this design's only collision
protection, already relied on elsewhere (§4.4, `CLAUDE.md`'s own hard
invariants) — so a fuse adds little on top of it while being one more
embedded part to replace if it ever blows. The OEM desk never had one
either. D4 (33 V bidirectional TVS) stays.

### 6.2 Q5: voltage rating first, then the gate driver

**Q5 is IRLZ44N (55 V), not IRLB8721 (30 V).** The IRLB8721 is a common
default for "logic-level MOSFET," but its 30 V VDSS doesn't clear this
29 V nominal / 30 V unloaded rail — at PWM turn-off the freewheel diode
clamps the drain to VSW plus a diode drop, putting it at or over absolute
maximum every cycle. Substitution criterion for any replacement: check
**Qg and VDSS**, not Vgs(th) — plenty of parts marketed as "logic-level"
still top out at 30 V.

The gate driver still isn't optional: at 3.3 V Vgs a logic-level MOSFET is
only partially enhanced, and at 20 kHz that's how you cook a part that
would otherwise dissipate under 0.1 W. This design drives Q5 from a
discrete BC337/BC327 push-pull (not an IC — see `schematics/gen/symbols.py`),
fed 5 V through the AND gate output. Avoid the ubiquitous IRF520 "MOSFET
trigger" modules — that FET isn't logic-level at all.

### 6.3 K1/K2 are bare relays, not a driver-included module

**This design drives the coil directly** (Q3/Q4 discrete transistor
switches, D2/D3 flyback diodes — see NETLIST.md's Drive section), not
through a prebuilt "2-channel relay module" board. Those Arduino-kit
modules already include their own opto-isolated input, driver transistor
and flyback diode, which would make Q3/Q4/D2/D3 redundant rather than
complementary if one were used here — don't substitute one in without
also removing this board's own driver circuit. What to check when buying
the bare relay itself:

- **Coil voltage** — must be 5 V; this design's coil drive assumes it, and
  a 12 V coil would draw roughly half the current for the same drive
  voltage, undersaturating the relay.
- **Contact rating** — typically 10 A 250 VAC / 10 A 30 VDC. Your 29 V is right
  at that DC limit; acceptable only because contacts are cold-switched
  (§Sequencing/hard invariants — relays only change state with the FET
  off and current decayed).
- **Pinout** — EN50005/"Form C" (the real Kicad symbol this design uses,
  `Relay_SPDT`) is the common footprint for this class of relay; verify
  before assuming a drop-in substitute matches pin-for-pin.

### 6.4 Connector parts (Mini-Fit Jr., 4 circuit dual row)

| Part | Molex no. | Legacy |
|---|---|---|
| Receptacle housing (holds female terminals) | `39-01-2040` | 5557-04R |
| Plug housing (holds male terminals) | 5559 series, 4-circuit | 5559-04P |
| Female crimp terminal | 5556 | |
| Male crimp terminal | 5558 | |

**Wire-to-wire pairs a 5557 receptacle with a 5559 plug.** Datasheets for the
5557 list 5566 and 5569 as mating housings — those are *PCB headers*, not the
wire-to-wire half. That is the most likely explanation for the first wrong
order, alongside Molex's naming: a "receptacle housing" holds female terminals
while a "plug housing" holds male pins, and the plug is the part that inserts
into the receptacle. Order by the terminals, not by the shape you are looking
at, and check the datasheet drawing.

The retrofit box needs a **5559 plug on one end and a 5557 receptacle on the
other**, so it drops into the existing cable run in only one orientation.

Make up a short 5557-to-5559 **coupler** at the same time and tape it inside
the leg. That is the one-minute revert, and it is worth doing while the parts
and crimp tool are already on the bench rather than at an awkward moment.

Because this is the ATX family, a PC 4-pin 12V CPU extension is mechanically
correct and costs a few euros. Two cautions: verify the pinout is
straight-through 1:1 rather than crossed, and PC cables use stiff 18 AWG that
may not sit well in a desk-sized strain relief. Crimping your own in 20 or
22 AWG gives a tidier result; 2 m at 1.8 A is a couple of hundred millivolts
round trip either way.

Build any extension by **matching wire colours end to end** rather than
trusting circuit numbering. One reversed pair swaps the rails.

**The board itself doesn't carry a Mini-Fit connector at all.** Each side
(motor housing, handset) terminates on the board in a 2-position screw
terminal instead (TB1, TB2, TB4, TB5 — 2.54mm pitch, solders straight onto perfboard,
no crimp tool needed for board assembly). A short pigtail, crimped
separately on the bench, carries each pair from its screw terminal to the
actual Mini-Fit half (still needed, still built exactly as described
above) that mates with the cable. One extra connection point per circuit
versus terminating the Mini-Fit directly at the board edge, traded for
never needing a crimp tool during board assembly or rework.

### 6.5 This design is deliberately all through-hole

A hand-soldered 2-layer PCB (`schematics/desk.kicad_pcb`). It started as
a self-milled 70×100mm board; revision 1 was fab-ordered, and revision 2 is
laid out for a fab at 70×92mm (see "Revision 2 layout" below). The reason
for through-hole-only holds either way: no reflow equipment.
Every substitution should preserve that, not just match electrically.
Substitution criterion is the **package**, not just the part:

| Part | Through-hole option |
|---|---|
| 74HCT123 | `74HCT123N` / `CD74HCT123E`, DIP-16, socketed |
| 74HCT08 | `SN74HCT08N`, DIP-14, socketed |
| BC337 / BC327 | TO-92 (already through-hole) |
| IRLZ44N | TO-220 |
| 2N7000 | TO-92 |
| SB560 | DO-201AD axial |
| TVS 36 V | `P6KE36CA` or `1.5KE36CA`, axial |
| Coil flyback | `1N4148`, DO-35 |
| SRD-05VDC-SL-C relay | bare relay, TO-5-ish THT (EN50005/Form C) |
| ACS712 | bare SOIC-8 chip on a generic SOIC-8→DIP-8 adapter, socketed like U1 |
| ESP32-S3-DevKitC | devkit module, socketed with 0.1" pin headers |

Every DIP part on this board is socketed, not just U1/U4 as originally
planned - noticed missing from the shopping list only after seeing a
render (see conversation), added for all of U2/U4/U3 once caught. Worth
it specifically because this board is hand-milled, not a plated-through-
hole fab board - pads are more fragile under a desoldering mistake here
than on a normal PCB, and sockets cost pennies.

**U5 (buck regulator) is the one deliberate exception.** The true
through-hole HV buck (`LM2596HVT`/`LM2576HVT`, TO-220-5) turned out to not
practically exist at hobbyist quantities anywhere checked — Reichelt, TME,
Mouser, Farnell direct, and Farnell-via-sinuss.nl all came up empty or
unconfirmed for the T-suffix part specifically (see conversation). The
real, in-stock option is `LM2576HVS-5.0/NOPB`, S-suffix, **TO-263-5 SMD**.
This doesn't violate the "no reflow" reasoning, though: TO-263-5 is 5
large gull-wing leads at roughly TO-220 pitch plus a thermal tab, one of
the more hand-solder-friendly SMD packages that exists — no hot air or
reflow needed, just a bit more dwell time on the tab. Checked directly
against TI's own datasheet: TO-220-5 and TO-263-5 share an identical pin
table, so this was a footprint-only change, no rewiring.

ACS712 (`ACS712ELCTR-05B`, §4.4) is SOIC-8, not through-hole itself — what
keeps the board through-hole is whatever it's mounted on, same reasoning
as U1. This design used the ACS724xLCTR-05AB before switching to ACS712
(same Hall-effect family, verified pin-identical against both datasheets
directly, pin-for-pin — not assumed from the similar part number or a
misleadingly-named KiCad library symbol, see conversation) purely because
the ACS724 bare chip proved nearly unsourceable, while ACS712ELCTR-05B is
in real stock at three-plus suppliers already in rotation for this
project. Either way, mounting the bare chip on a generic SOIC-8-to-DIP-8
adapter (0.3"/7.62mm row spacing, already in inventory) instead of a
ready-made carrier (Pololu, in this design's earlier revisions) drops two
things that carrier provided for free: a 0.1uF VCC bypass cap and a 1nF
FILTER-to-GND cap, both confirmed against Allegro's own ACS712/ACS724
application circuit (identical circuit on both parts' datasheets, not
just the Pololu board). Both are now discrete parts on the main schematic
instead (C2, C3) - see NETLIST.md.

**Revision 2 layout.** Re-placed from scratch onto a 70×92mm fab board
(was 70×100). What changed, and why:

- *Low parts sit under the devkit.* The devkit band alone took 37 of the
  100mm, with nothing under it. U2, U3 (socketed DIPs), horizontal
  resistors and ceramic discs now sit between its header rows. The devkit
  footprint's courtyard covers only the two header strips and the antenna
  end, so DRC allows this. Height budget: ~11mm from board to devkit
  underside (8.5mm female header plus a 2.5mm male-pin spacer), so parts
  there must stay under ~9.5mm. **Inferred from typical header heights,
  not measured on the headers in hand: measure before ordering.** A
  socketed DIP is ~8mm. No copper pour under the antenna; tracks are
  allowed there, ~11mm below it.
- *Two-lead parts lie flat.* The first rev-2 placement stood resistors
  outside the devkit, D2/D3, the SB560s and the TVS on end, which got the
  board to 70×85mm. That went too far: a standing diode hides its band, so
  polarity is easy to get wrong at assembly. All now lie flat (7.62mm
  pitch for resistors and 1N4148s, 12.70mm for SB560s, 10.16mm for the
  TVS), for 5mm more board.
- *Fab rules, not mill rules.* 0.3mm tracks at 0.2mm clearance, 0.8/0.4
  vias (`desk.kicad_pro`); power nets stay 1.0mm with 1.2/0.6 vias (a
  0.4mm-drill via is marginal at the 1.8A limit; the first rev-2 route put
  MOT_1 through one). At the old mill rules
  (0.5/0.4) no track fits between two 2.54mm-pitch pins (0.84mm gap), so
  every devkit header row and DIP is a wall, and the router left nets
  unrouted. `reroute_pcb.py` now reads the rules from the project file.
- *Four silkscreen warnings accepted.* The wire-entry arrows of TB1/2/3/6
  reach ~0.2mm past the top edge. Moving the blocks in would need U1 moved
  too (0.4mm between their courtyards). The arrow is cosmetic; silk past
  the outline is normally just clipped (assumed, not confirmed with the
  fab). JLCPCB publishes no silk-to-edge rule (checked
  2026-12-07; only pad-to-silk 0.15mm and copper-to-edge 0.2mm).
- *Buck and ground, after an independent review.* D7's cathode and C4 sit
  next to U5's pins (TI's layout guidance; D7's anode, lying flat at
  12.7mm, ends up ~14mm from C4's ground, see the next review below), /SW is routed 1.0mm, U5's tab
  and the motor-return pads connect solid rather than through thermal
  spokes (U5's pin 3 lead was solid too, but the tab is the same node
  and carries the heat; solid, the thin lead was the likeliest cold
  joint, so it went back to spokes), and the two GND pours are stitched with vias on a 5mm grid
  (before, they met only at through-hole pads, and U5's SMD ground pins
  were on F.Cu alone). C8 moved next to GPIO2's pin. Freerouting took
  /SW from U5 to D7 through a via and back; it was put on F.Cu by hand
  (a via in the switch node is inductance in the fast-edge loop, for
  nothing). A re-route can bring the via back, so check after one.
- *Second review: five adversarial passes (two models, circuit and PCB
  each, plus firmware and docs), 2026-12-07.* Nothing board-killing was
  found. What changed on the board:
  - *KICK drives U2's B input, A is grounded.* With KICK on A and B/Clr
    tied high, U2 idled at A=L, B=H, where Clr rising with +5V at
    power-up is a trigger (74HCT123 truth table), and so is KICK falling
    through R12 when the ESP32 resets mid-kick: WDOG high for ~100ms with
    no kick. R8–R10 still held the drive off, but invariant 1 said the
    kick must come from the control loop. Idling at A=L, B=L, neither
    fires; the firmware's toggle works the same on B's rising edge.
  - *DIR_A moved GPIO39 → GPIO5.* GPIO39 is MTCK, whose ~45k internal
    pull-up is on from reset until firmware sets the pin up (ESP32-S3
    datasheet Table 2-1, note 7). Against R8's 10k that held DIR_A at
    ~0.6V, near the HCT08's 0.8V VIL max, so R8 alone (invariant 4) no
    longer guaranteed it. R8 = 2k2 would also have fixed it, but a new
    value to buy; GPIO5 has no reset pull.
  - *C5 on a 10mm/5mm footprint.* The part bought (Samwha
    `RD1V477M10016BB`) is 10×16mm at 5mm pitch; the 8mm/3.5mm footprint
    would have bent its leads and put the can against L1.
  - *U2/U3 on the `_Socket` footprints.* They are socketed; on the bare
    DIP footprint a socket body left ~0.1mm to C6/R7, which DRC could not
    see. U3 and the resistor columns moved 0.4–0.8mm right.
  - *29V nets get 0.4mm clearance, +5V is 0.8mm.* A "Power" netclass in
    `desk.kicad_pro` (so DRC checks it, and `reroute_pcb.py` routes to
    it): at 0.2mm, a solder bridge between a 29V track and +5V would take
    out the ESP32, U2, U3 and U4. +5V was 0.3mm end to end.
  - *No stitching via inside a pad.* Two sat in U5's tab, where the mask
    opening leaves them untented to wick solder from the joint.
  - *Fab rules closer to JLCPCB's* (copper-to-edge 0.3, hole clearance
    0.25, hole-to-hole 0.5, via ring 0.15), so `make check` would catch a
    regression; the board already met them.
  - *Labels and a revision mark.* Six identical terminal blocks, and 29V
    on TB2/TB4/TB6 kills the board: each now says what its pins carry,
    left to right as seen from the top ("+29V GND", "M1 M2", "GND 3V3",
    "SDA SCL", "HB HA"), centred on its own pins. The top row had no
    room for that between the blocks and the devkit header, so the board
    grew 2mm to 70×92mm. A label may displace a GND stitching via (three
    did). "desk-retrofit rev 2" tells it apart from the first board.

  Not changed, and why: D7 was left where it is. Flipping it puts the
  anode by U5 but the cathode 12.7mm away, so /SW gets long instead, and
  C4, L1, D1 and U5's tab leave no spot nearer C4's ground; the two PCB
  reviews measured the loop alike (~74–90mm²) and one judged it fine for
  the LM2576's 52kHz. FB still taps +5V at L1, not C5 (the fixed-5V
  part's divider is internal and low impedance; one review put the extra
  ripple at ~7mV). No ceramic was added on VSW near D1 (EMI only).
- *Tooling.* `gen/sync_pcb.py` does "Update PCB from Schematic" from the
  command line; `make check` now runs `drc_check.py`, which fails on
  anything but silkscreen, schematic parity included (the check whose
  absence let revision 1 ship with 42 dead pads, §5 item 14).
  `gen/place_refs.py` puts each reference beside its part: clear of pads
  and other silkscreen, nearer that part than any other, and not under a
  body, where it can't be read once the part is fitted. The library
  defaults left references off the board, under bodies and over each
  other. It runs after `reroute_pcb.py` and avoids vias too: run first, it
  left nine references on GND stitching vias, where the hole breaks the
  printed text.
- *3D models, for the render only.* KiCad 10 names models it doesn't ship
  for the Hongfa relay, the Xinya terminal block and the Vishay toroid, so
  the board overrides them per footprint: the Sanyou SRD model for K1/K2
  (the fitted Songle SRD-05VDC-SL-C is the same SRD body; offset −2/−6mm onto the
  Hongfa pads), the Phoenix MPT 2.54mm block for TB1–TB6 (same pins and
  outline), and `schematics/3dmodels/` for L1, a plain ring at the
  DPT330A3's 16.5 × 9mm. U2/U3 show their sockets with the chip lifted
  4mm, onto the socket model's top. U4 shows what is fitted: two 1×4 pin
  strips (flipped, long pins into the socket), a plain green adapter
  board from `schematics/3dmodels/`, and the SOIC-8 on it, turned 90° to
  the DIP rows as the adapter has it. The overrides live in the board file, so `sync_pcb.py`
  drops them for any footprint it swaps or `--refresh`es.

A single-sided milled variant was tried and set aside. With pads made
bottom-only and top-side runs turned into wire jumpers, the same placement
routed completely but needed 39 jumpers, too many to hand-wire reliably
(§5 item 10). Freerouting 2.3 ignores layer/via costs in the DSN, so it
cannot be told to avoid them: a single-sided board needs its own
placement, not this one. Open in `TODO.md`.

### 6.6 Sourcing (Netherlands)

Ruled out, with reasons, so they are not re-evaluated:

- **Digikey** — ~€25 shipping on small orders.
- **Farnell direct** — private-customer orders need a write-in request
  (email/fax/post) and prepayment, not normal checkout, on top of the €50
  minimum. **sinuss.nl** is a live, working Farnell/element14 private
  reseller for NL/BE (confirmed directly, unlike muxtronics.nl's own
  Farnell-intermediary service, which is dead) — usable if a Farnell-only
  part is unavoidable, but at a real price premium (30–50%+ over Farnell's
  own business pricing, confirmed directly) - not worth it for anything
  also stocked at Reichelt/TME.

Working pattern, per actual checked availability (see conversation for
the full supplier-by-supplier matrix):

- **Reichelt** — jellybeans and basic semis: resistors, caps, diodes
  (1N4148, SB560, TVS), 2N7000, IRLZ44N, `74HC123N` (also at Mouser and
  Farnell direct - TME is the actual outlier here, not Reichelt), screw
  terminals.
- **TME** — `SN74HC08N`; the `LM2576HVS-5.0/NOPB` SMD buck (§6.5 - the
  through-hole HV buck isn't practically available anywhere at hobbyist
  quantities); the SRD-05VDC-SL-C's real named equivalent, Omron
  `G5LE-1-5VDC` (5V coil, SPDT/Form-C, 10A/250VAC-30VDC — exact spec
  match, the bare Songle part itself is a module-market item most proper
  distributors don't stock discretely); and `ACS712ELCTR-05B` — confirmed
  in stock by hand after automated checks kept giving contradictory
  stock figures for it. Between this and the buck/relay, TME covers
  enough that **Mouser isn't needed at all** for the current design.
- **Modules** (ESP32 devkit, etc.) — TinyTronics (Ede), Kiwi Electronics,
  Opencircuit (Zaandam) or Antratek.
- **PCB blank** (70×100mm copper-clad) — not found at any of the above;
  expect to need a hobby/eBay/AliExpress source, as originally
  anticipated.

Substitutes worth recording:

- **IRLZ44N** → any 55–60 V logic-level N-channel in TO-220. Check **Qg and
  VDSS**, not Vgs(th) — see §6.2.
- **74HC08** → 74HC00 with inverted logic, or 74HC11 triple 3-input AND.
- **ACS712** → 10 mΩ shunt + INA240 (in the motor leg, not the FET return -
  same reasoning as §4.4), but INA240 is SOIC-8 and needs a breakout too -
  same treatment as ACS712 itself (§6.5), not a way to avoid one.

---

## 7. Firmware

ESPHome, with motion control in a custom external component.

Pure YAML cannot do this safely. Three reasons, all in the safety path:

- The watchdog kick must come from the control loop, not a timer. ESPHome's
  `interval` runs in the cooperative main loop, which WiFi work can stall for
  hundreds of ms. Solving that with a hardware LEDC pulse is worse — it keeps
  kicking through a hang, making the monostable decorative.
- Relay sequencing is a small state machine with real timing constraints.
- `adc` sensors poll on the order of seconds. Useless for collision detection.

What ESPHome earns: OTA, logging, web server, Home Assistant integration, and
LVGL for the screen. Inheriting `cover::Cover` makes the desk a first-class HA
entity with open/close/stop and no glue. Position comes with phase 2 (§7.3).

### 7.1 Structure

```
config/
  desk.yaml
  my_components/
    desk/
      __init__.py      (empty)
      cover.py         config schema + codegen
      desk_cover.h
      desk_cover.cpp
```

`cover.py` declares the YAML keys and emits C++ setter calls into the
generated `main.cpp`. Anything configurable goes there; anything fast goes in
the `.cpp`.

### 7.2 Control loop

A FreeRTOS task pinned to **core 0**, ticking at 200 Hz via `vTaskDelayUntil`.
WiFi lives on core 1 and cannot stall it. Each tick reads current, runs the
state machine, updates PWM duty, and *then* kicks the watchdog — after a
completed iteration, never on a timer.

States: `IDLE → SETTLING → RAMPING → RUNNING → STOPPING → DECAYING → IDLE`,
plus a latched `FAULT`. Relay writes are legal in `IDLE` only, and every
direction change routes through `SETTLING`. Enforcing that structurally is
what stops a future refactor quietly switching a relay under load.
`apply_relays_()` refuses (and logs) a write from any other state.

**Why `DECAYING` exists.** The first version released the relays in the same
tick that `STOPPING` reached 0% duty, and `fault_()` set duty 0 and released
the relays together. Both broke §4.5's sequencing rule: Q5 off *and* current
decayed (`settle_ms`, 50 ms) before any contact moves. Every exit now passes
through `DECAYING` (FET off, relays held for `settle_ms`) and then `IDLE`,
which is what releases the relays. A fault turns the FET off at once, waits
in `DECAYING`, releases in `IDLE`, and only then latches into `FAULT`. So
`FAULT` always holds the relays released (brake), rather than writing them
itself.

**Ramp-down starts from the duty on entry.** `STOPPING` first ramped from
100% whatever the actual duty was. A short tap that stopped at, say, 3% duty
therefore stepped up to ~98% before falling. It now falls from the captured
duty at the full-scale slope (100% per `ramp_down_ms`), so a short move also
stops sooner.

**Current zero is measured, not assumed.** The ACS712 is ratiometric: its
0 A output is VCC/2, and VCC is the 5 V buck rail (±5%), so the nominal
2500 mV can be off by ±125 mV, which is ±0.68 A. That is larger than the
0.10 A limit-switch threshold. `IDLE` therefore tracks the zero with a
moving average (~0.3 s time constant), since current is known to be 0 there.
If the zero drifts more than ±150 mV from 2500 mV (the rail tolerance plus
margin), the firmware faults instead of following it. Past that point the
sensor or its supply is broken, and a zero that far off could hide a stall. Sensitivity (185 mV/A) is ratiometric too and is
*not* corrected. Its ±5% matters far less than the offset, and correcting it
from the same reading would also scale the ADC's own offset error into the
result.

**Stall detection is an interim rule.** It faults when |I|, low-passed over
~25 ms so a single noisy sample cannot restart the timer, stays at or above
`stall_current` (1.7 A) for `stall_ms` (300 ms), in `RUNNING` only. At full duty
the PSU caps motor current near 1.8 A, so a stall shows as current *pinned*
at the limit, not as an overshoot (see §5, correction 15). It is not checked
in `RAMPING`, where motor current can legitimately exceed supply current. Two
known weaknesses:
- §2.4 *infers* that a loaded raise runs close to the supply limit. If it
  really sits at the limit, this rule false-trips on heavy loads.
- The 0.1 A margin is only ~5% against ADC and sensor error.

Both get settled by the current traces in §8.2. Those traces are also the
prerequisite for the dI/dt-against-baseline detector that APPENDIX §1.1
recommends, which is what should eventually replace this rule.

**Clearing a fault.** A stop command (rocker release, or stop from Home
Assistant) clears `FAULT` once it has been latched for at least 2 s. A stop
that arrives earlier is discarded. Letting go of the rocker promptly after a
fault therefore leaves it latched, and clearing takes a fresh press. The rule
is time-based only: holding the rocker more than 2 s past the fault and then
releasing it *does* clear the fault. The pending move request is dropped when
the fault fires, so the desk never resumes a move on its own after the clear. Before
this, `FAULT` had no exit except a reboot.

Starting parameters: 20 kHz PWM, 500 ms ramp up, 300 ms ramp down, 50 ms
settle. Tune the ramps by feel.

### 7.3 To fill in

- `read_current_()` is implemented (both IDF 4.x `adc1_get_raw` and 5.x
  `adc_oneshot_read` paths, selected via `ESP_IDF_VERSION` - see
  `desk_cover.cpp`). The component now compiles warning-free on ESPHome
  2026.10 (IDF 5.x path), but is not yet flash-tested against real
  hardware. Why the YAML specifies `esp-idf` rather than Arduino at all:
  ESPHome's `adc` sensor is far too slow for a 200 Hz control loop.
- Relay `inverted:` flags follow this board's own direct-drive polarity
  (AND-gate through the 2N7000 coil drivers — see §6.3/NETLIST.md's Drive
  section), fixed by this design, not something a swappable module would
  determine.

- **No position in phase 1: dead reckoning was removed.** The first firmware
  estimated position as nominal speed × duty × time. A review found it
  never stopped at a target, assumed position 0 at boot, and was unclamped.
  Those were fixable, but the estimate itself is not worth having:
  - Speed varies with load (§1.1), and a loaded raise is inferred to run
    near the supply limit (§2.4).
  - Down is faster than up, because gravity assists it.
  - At low duty under load the motor may not turn at all, yet the estimate
    counts it as moving.
  - Error accumulates with every short tap until the next limit hit.

  The ramps, which looked like the obvious error source, are actually the
  smallest one: they were already modelled through duty and cover only a
  few mm.

  Removing it fixed a real bug in passing. `cover.open`/`cover.close`
  arrive as position targets of 100%/0%, so the rockers moved the desk
  *through* the position estimate, and DOWN did nothing after boot until
  the desk had first moved up.

  Now open/close drive in that direction until stop or a limit switch. The
  cover does not advertise position, and reports *closed* only after
  hitting the bottom limit. Otherwise it reports *open*, with assumed state
  so both directions stay available in Home Assistant. `travel_mm` and
  `speed_mm_s` were dropped from the config with it. Position returns with
  real sensing in phase 2 (§8).

**Flash with the motor unplugged first.** Watch the log and the current sensor
before anything can move.

---

## 8. Phase 2 — position feedback and presets

Phase 1 deliberately has no absolute position sensing. Presets need it.

> Full option analysis, including mounting constraints, range limits and the
> approaches that will not work, is in **`APPENDIX.md` §2**. The summary below is
> the decision, not the reasoning.

### 8.1 Direction

Leading candidate is a **VL53L1X time-of-flight sensor** aimed at the fixed
foot plate. Absolute encoding is not worth paying for, because the bottom
limit switch already gives a repeatable mechanical reference detected by
current collapse — one trip down re-homes the desk.

> Full analysis — mounting constraints, the range limit that could sink it,
> incremental optical and magnetic alternatives, commutator ripple counting,
> and why an IMU cannot do this — is in **`APPENDIX.md` §2**.

**Board prep done now, ahead of the actual build (see conversation):**
SDA/SCL break out to a real connector, `TB3`, a 5th screw terminal of the
same type as TB1, TB2, TB4, TB5, fully routed and DRC-clean. +3V3/GND for the sensor
were first planned as a second wire under each of `TB2`'s screws (a
dedicated `TB6` was tried and dropped on the hand-milled board, where
space was tight). Board revision 2 brings `TB6` back: a fab board has the
room, and it removes the unchecked assumption that TB2's rising clamps
take two wires each.

**SDA/SCL are on GPIO38/GPIO41, not GPIO12/GPIO13.** The original choice
(physical pins 18/19 on U1's footprint) turned out to sit in a part of the
board that's already at real copper capacity - neither Freerouting nor
careful manual routing could get a single track out from there, regardless
of where TB3 sat. GPIO38/41 (physical pins 35/38) sit immediately next to
DIR_A/DIR_B/PWM (pins 36/37/39), GPIOs that already route successfully
from that same neighborhood - moving to them, and relocating TB3 close by
(rotated 90° to fit the only free space in that corner), routed cleanly on
the first attempt after that. Neither is strapping/PSRAM-reserved/native-
USB, same constraints as the original choice. Firmware should target
GPIO38 (SDA) and GPIO41 (SCL) for this reason - not the GPIO12/13 an
earlier version of this section named.

**Board revision 2: SCL moved again, to GPIO21.** The routing reason above
was specific to the hand-milled board; a fab board laid out from scratch
doesn't share it. GPIO21 sits on the same header side as GPIO38, so TB3 now
wires straight to U1 instead of by label. GPIO37, the obvious neighbour,
is out: GPIO35-37 belong to the octal PSRAM on this N16R8 module.
Firmware should target **GPIO38 (SDA) and GPIO21 (SCL)**. GPIO38 also drives
the DevKitC-1 v1.1's RGB LED, so I2C traffic will flicker it; harmless, and
moving SDA to GPIO47 would avoid it if that ever matters. The unit on hand
is a clone (see §5 item 14) whose LED sits on GPIO48 behind an open
"RGB" jumper, so there it does not apply.

### 8.2 Data worth logging from day one

Current against time for a full travel in each direction, and coast distance
after cutoff at various speeds. That's exactly the calibration data phase 2
needs, and you get it free by using the desk. If commutator ripple turns out
to be cleanly visible on the current-sense trace, the cheapest option may be
the one already built.

---

## 9. Open questions

- Exact position of the limit switches inside the leg is inferred from
  behaviour; the leg was never opened.
- The polarity convention at each limit (which probe orientation gave 0.6 V)
  was not written down. Two-minute remeasure, needed before wiring the relays
  so "up" is actually up.
- Wire colour to circuit number is predicted but unconfirmed (§1.6), and is
  **not required** for the build — noted only for completeness.
- Which of yellow / white is supply positive was never recorded. Also not
  required: circuits 3 and 4 are identified on the connector itself.
- The housings carry no legible moulded circuit numbers, but §1.6's numbering
  is now confirmed against Molex's own SD-5557-003 drawing, not just this
  file. Still worth marking the MOT_A cavity with paint so the physical part
  carries the convention directly, rather than requiring a lookup.
- ERC has been run (`kicad-cli sch erc`): 127 violations, all triaged as
  either documented gaps (unused MCU pins, U2/U3 spare units, SDA/SCL
  pending Phase 2) or artefacts of this design's power-flag/embedded-symbol
  conventions — no structural defects found.

---

## 10. Files

| File | Purpose |
|---|---|
| `APPENDIX.md` | Background, rejected alternatives, phase-2 analysis — not required to build |
| `CLAUDE.md` | Project context for Claude Code |
| `SHOPPING_LIST.md` | Purchase-ready BOM, grouped by supplier — see §6 for the narrative version |
| `schematics/desk.kicad_sch` / `.pdf` / `.svg` | **The chosen schematic design** |
| `schematics/desk.kicad_pcb` | **The chosen PCB layout** — 70×92mm, 2-layer, fab-ordered (§6.5) |
| `schematics/NETLIST.md` | Connectivity reference, generated + annotated |
| `schematics/gen/` | Generator and its dependencies — see `CLAUDE.md` |
| `enclosure/shell.scad` / `.stl` | 3D-printable enclosure (single open-bottom shell) — component clearance is an estimate, see the file's own header comment |
| `my_components/desk/` | ESPHome external component |
| `desk.yaml` | Example ESPHome config |

Schematics are KiCad 7 format (`version 20230121`); KiCad 7, 8 and 9 open them.
Symbols are embedded (either hand-drawn or copied from real KiCad libraries),
so there are no external library dependencies at open-time. Regenerate with
`cd schematics/gen && make` (or `python3 sch.py`, then
`kicad-cli sch export pdf ../desk.kicad_sch`).

---

## 11. Safety notes

- Mains lives in the PSU. All work here is on the 29 V side. Do not open the
  supply.
- 29 V will not hurt you, but a dead short across it will make a mess. The
  supply can deliver 1.8 A continuously and rather more from its output
  capacitance.
- The spindle is self-locking and holds the load unpowered. This is what makes
  coast an acceptable failure mode, and it is the single assumption most worth
  re-verifying if the frame is ever changed.
- The 1.8 A supply limit is part of the safety story on a desk with no
  anti-collision. Replacing the PSU with something beefier removes protection
  the design depends on.
