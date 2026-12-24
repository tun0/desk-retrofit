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

The 1.8 A is a continuous rating, not a current limit: on the desk the
supply holds 29.0 V while delivering 3–3.5 A (§2.4).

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

9 A per circuit is well over the 3–3.5 A the motor draws raising (§2.4).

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
dab of paint or nail varnish on the circuit 2 cavity (positive raises). Then the
mark is the definition and no orientation reasoning is ever needed again. The
housings are polarised, so the box itself cannot be mated the wrong way round.

**Polarity, measured:**

| Applied | Result |
|---|---|
| 3→2 and 4→1 (circuit 2 positive) | **UP** |
| 3→1 and 4→2 (circuit 1 positive) | **DOWN** |

**Naming convention:** the motor nets are
**MOT_1** and **MOT_2**, named by connector circuit, and the board is
direction-neutral. The polarity table above is what `desk.yaml` is configured
from: circuit 2 positive = UP, so the relay that pulls MOT_1 to return (K1)
is `relay_up:`.

Naming by circuit rather than by direction keeps the drawing from ever
having to decide which pin "up" is: every direction-dependent part (relays,
rockers, current sense) is swapped in firmware config instead. (`MOT_A`
in §5 is circuit 2.)

**On wire colours — not needed.** The colours in §1.4 did one job: deriving
the rocker topology. Everything downstream works in circuit numbers, because
the box mates with connectors rather than cutting into the cable, so a
conductor's colour mid-run never comes up. The connector end also carries a
moulded protector sleeve, so the colours are not visible there anyway.

For the record, the mapping is *predicted* but unconfirmed: red is the UP
rocker's common and the rockers rest on NC → V+ (§2.4), so red goes negative
while raising, making **red = circuit 1** and **grey = circuit 2**. If it is ever wanted, it can be had without opening the handset:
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
| 3 | Park at the **bottom** stop, diode mode across the motor pair | the conductor reading ~0.6 V with the **red** probe on it is **circuit 2** (positive raises) |

Step 3 works because at the bottom stop the limit switch is open and its
bypass diode passes only the escape direction, which is up.

---

## 2. Measurements and what each proved

Every measurement below was taken with mains disconnected unless noted:
§2.1's supply voltage and §2.4's running current and voltage were
measured powered.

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

Locked-rotor current would be 29 V ÷ 2.5 Ω ≈ **11.6 A**. The supply is
labelled 1.8 A, but that is a continuous rating, not a limit. Measured on
the desk with the stock handset, a Maustool MT109 (true RMS, DC amps, 10 A
input) in series with the black wire of a cut handset extension cord, and
across the supply pair for voltage:

| | Current | Supply voltage |
|---|---|---|
| Idle | — | 29.7 V |
| Raising, normal load, mid-travel | 3.0–3.5 A, not steady; MAX hold 3.68 A, above 4 A seen | 29.0 V |
| Lowering | 0.5–0.7 A; MAX hold 0.65 A | — |

The MAX-hold values include the start-up surge. Raising takes about 95 W
from a supply labelled 52 W, with 0.7 V of sag: it holds its voltage at
twice its rated current. Where and how it does give up (trip point;
constant current, foldback, hiccup or latch) is not measured, only that
it is above 4 A. Practical consequences:

- **The supply is not collision protection.** A jammed desk at full duty
  heads for locked-rotor current, bounded only by the supply's own trip.
  The firmware's current cap (§7.2) is what limits the force on an
  obstruction.
- **Do not fit a bigger PSU anyway.** If the cap fails, the supply's trip
  is all that bounds the current, and a bigger supply raises it. The
  manual's duty cycle (10% at half load, or 2 min continuous) is what the
  motor is rated for.
- Raising takes ~95 W for ~15 W of lift (~60 kg at 25 mm/s: the 40 kg
  maximum load plus an estimated ~20 kg of top and frame, not weighed). A
  self-locking spindle is inefficient by design (inferred), and the
  manual's "speed depends on load" fits a motor working this hard.

### 2.5 The as-found circuit

```
SW4 (UP rocker, SPDT):
    NC ── V+
    NO ── V−
    COM ── [LIM_top ∥ D_down] ──┐
                                 │
                                (M)
                                 │
SW3 (DOWN rocker, SPDT):         │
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
| on | on | both ends on MRET → the winding is shorted: **brake**, whatever Q5 does (never commanded) |

No combination shorts the supply.

The signal chain therefore runs `DIR_A → U3 → Q3 → K1 = up` and
`DIR_B → U3 → Q4 → K2 = down` (same chip, different gate units - see
NETLIST.md), which is what `relay_up:` and `relay_down:` in
`desk.yaml` are wired to. The current sensor sits in the K2 (MOT_2) leg; either
leg works, since it only needs to be inside the freewheel loop, and the
firmware compares the current's magnitude, not its sign.

### 4.3 The handset

Permanently removed from the motor circuit. The board feeds it **3.3 V** and
reads the rockers as dry contacts — high at rest through the OEM NC contact,
low when pressed. R5/R6 (5k1) pull HND_A/HND_B up on the handset side of
R3/R4, so only the contact and cable resistance divide against them: a
press reads low (under the ESP32's 0.83 V threshold) up to ~1.4 kΩ of it.
These are the OEM power contacts, worn by years of switching the motor, and
with the pull-ups on the GPIO side (R3/R4 then in the divider too) the
limit was ~570 Ω. R3/R4 (1k) protect the GPIOs. The GPIOs' own ~45k
pull-ups are on as well: an open R3/R4 joint or a loose devkit socket pin
would otherwise leave the input floating, and a float can read as a press.
They cost ~0.2 kΩ of that tolerance (~1.6 kΩ without them). The handset's
3V3 is the devkit's rail, unprotected on purpose: a series resistor there
would turn a cable short to GND into a held press, while a direct short just
collapses the rail and resets the ESP32 with the drive off. A pinched
cable shorting HND_A or HND_B to GND does the same: at rest each rocker
sits on NC, so that conductor is the 3V3 rail, and the ESP32 resets with
the drive off, in a reboot loop while the short lasts.
Same cable, same connectors, different job.

### 4.4 Current sensing

An **ACS712ELCTR-20A-T** sits in the motor leg, *not* in the FET return (same
Hall-effect family as the ACS724-5AB this design used earlier, pin-identical,
chosen for stock — §6.6). The ±20 A part, not the ±5 A -05B: the motor runs
at 3–3.5 A and a blocked one heads for 11.6 A (§2.4), which would put the
current cap at the edge of the -05B's range. With low-side
chopping the FET only carries current during the on-time; freewheel current
bypasses it entirely, so a low-side shunt would read a chopped fraction and
need synchronous sampling. In the motor leg the sensor is inside the freewheel
loop and reads true motor current continuously.

Its output is centred at 2.5 V, 100 mV/A (Allegro's datasheet, typical;
96–104), so 0.5–4.5 V over ±20 A and 3.66 V at a locked rotor's 11.6 A.
R1/R2 (10k/20k) divide that to at most 3.0 V at the pin, 2.0 V at the
default 5 A cap. Noise is 11 mV p-p typical, ~0.1 A: in amps the same as
the -05B's 21 mV at 185 mV/A. **ISENSE must
be on ADC1** — ADC2 is unusable while WiFi is active.

### 4.5 Failsafe layer

- **Boot state.** R8/R9/R10 hold all three drive lines at "off" before firmware
  runs. These *must* sit on non-strapping GPIOs — on the classic ESP32 avoid
  GPIO0, 2, 12 and 15, since a pull resistor there fights the bootloader and
  GPIO12 pulled high selects the wrong flash voltage. The S3's strapping set
  differs; the principle holds. Nor may the pin carry an internal pull or
  be driven by the ROM before firmware runs: GPIO39 (MTCK) has a ~45k
  pull-up from reset (ESP32-S3 datasheet Table 2-1, note 7), which against
  a 10k pull-down sits near the HCT08's 0.8 V VIL max, and GPIO40 (MTDO) is
  driven high in USB download boot. DIR_A/DIR_B/PWM are GPIO5/41/42.
  Behind U2/U3 the same holds without them: R18 keeps WDOG low and
  R19/R20 the 2N7000 gates, so a missing or badly seated socketed chip
  leaves no CMOS input floating into a drive path.
- **USB-only power.** With the devkit on USB and the board unpowered, the
  GPIOs still drive KICK/DIR/PWM. R14–R17 (1k in series) limit what flows
  through U2/U3's input clamp diodes into the dead `+5V` rail to ~3 mA,
  inside their ±20 mA rating. In normal running each 1k forms a divider with
  the 10k pull-down behind it (R8–R10), so a high GPIO arrives as ~3.0 V,
  well above the HCT's 2.0 V threshold; KICK (100k, R12) arrives at 3.27 V.
- **Watchdog.** A 74HCT123 retriggerable monostable (~100 ms, HCT for the
  3V3 inputs) gates all three drive lines through a 74HCT08. The ESP32 must
  keep kicking it: KICK drives the B input (rising-edge trigger), A is
  grounded and Clr tied high. Idling at A=L, B=L, the truth table has no
  trigger but a kick; with B and Clr high and KICK on A instead, Clr rising
  at power-up and KICK falling through R12 at an ESP32 reset are both
  triggers. Clr rising with B high is still a trigger, though: if +5V comes
  up (supply applied, or recovering from a supply trip's brownout) while a USB-powered
  ESP32 is hung with KICK, a DIR line and PWM high, U2 enables drive for
  one ~100 ms pulse with no kick. That needs USB attached, a hang with
  those three lines high, and a +5V rise all at once, and it is bounded to
  one pulse per rise, so it stays documented rather than fixed (the fix,
  KICK AC-coupled into B, adds parts to the watchdog's own path). NXP's
  74HC/HCT123 datasheet also notes the output may pulse once at power-up;
  R8–R10 hold the drive lines low through that, as the ESP32 is still
  booting. This sits
  **downstream of the MCU** deliberately: LEDC PWM keeps running in hardware
  after a firmware hang, so stopping PWM in software is not a safety measure.
  So one solder bridge must not bypass it: the board keeps the ungated drive
  nets (GPIO side of U3, and KICK) 0.5 mm from `/WDOG` and U3's outputs
  (§6.5), and from the +5V and +3V3 rails, which would hold `/WDOG` high
  for good. D10 (BAT85, RCext to +5V) is NXP's recommended diode for a fast
  VCC collapse: without it C1 discharges into U2 through RCext.
- **Sequencing.** Relays change state only with Q5 off and current decayed
  (~50 ms, and the firmware also waits for U4 to read under 0.3 A before
  energising a relay, since a coasting motor's brake current flows through
  the NC contacts). Switching contacts under a couple of amps of inductive DC is how
  relays weld, and a welded direction relay on a desk is a genuinely bad
  failure. On a watchdog trip this holds automatically: Q5 turns off in
  microseconds while relays take milliseconds to release. Recovery needs
  the firmware's help: when kicks resume, U3 re-enables the relay and PWM
  in the same instant, which would close the contacts under load. So a
  tick more than 40 ms late faults (FET off at once) and kicking waits
  until `IDLE` has released the relays (§7.2).
- **Coast is safe.** Loss of drive leaves the desk where it is, because the
  spindle is self-locking. This is why the stock desk isn't dangerous despite
  having no electronics at all.
- **Duty cycle.** The firmware enforces the manual's 10% / 2-minute limit
  (§7.2). Thermal damage is the boring failure mode.
- **Travel timeout.** Full range is 500 mm at a nominal 25 mm/s (~20 s),
  slower under load, so continuous drive over 35 s is a fault.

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
   the supply as the existing collision protection. That premise was
   itself wrong (correction 17); the firmware's current cap now does
   that job.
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

Revision 2 is for a fab house instead of being hand-milled, after the
milling investigation above (and the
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
MOQ and 1-2 weeks) replace milling's slow-but-immediate turnaround. The
fab board became the design (§6.5).

14. **Ordered the fab board without ever checking the schematic against a
    datasheet, or the PCB against the schematic.** The first fab board was
    assembled and powered before any of this was found; C5 reading ~1 V
    was the first symptom. A full check then found five independent
    faults, each of which alone stops the board working. All are fixed in
    `sch.py`; the PCB has since been re-laid-out as revision 2 (§6.5).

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
      before tolerance. Now 470 µF, general-purpose: TI warns that very
      low ESR (under ~0.03 Ω) can destabilise the LM2576's loop.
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
    0.45 V / 0.8 W at 1.8 A (~2 W at the measured 3.5 A, §6.1); its anode side is the new `VIN` net. A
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
      which this table does not show; DIR_A moved to GPIO5, §4.5.)
    - **C3 1n → 47n, plus C8 100n at GPIO2.** 1n on U4's FILTER left
      ~80 kHz of bandwidth, so sensor noise and 20 kHz PWM ripple reached
      an ADC the firmware reads one sample at a time for end stops. 47n
      with U4's internal ~1.7k is ~2 kHz; C8 is the ADC's sample-and-hold
      reservoir behind the 6.7k divider, ~240 Hz, still settled well
      inside one 5 ms loop.
    - **C4 → 63 V low-ESR.** Its 50 V rating sat at D4's clamp voltage, and
      the motor PWM's ripple runs through it. On a blocked start that ripple
      reached ~2 A rms, over twice the 0.88 A rating, until the firmware
      started capping motor current at partial duty (§7.2), which holds it
      under ~0.85 A rms for at most a few seconds. (That figure assumed
      the 1.8 A supply limit; correction 17 and §7.2 have the current one.)
    - **Sheet note corrected.** It said contacts are "cold-switched even
      in a fault" and that loss of drive is coast. On a watchdog trip the
      supply current is gone, but the relays still open onto the motor's
      back-EMF; and with both relays off the motor is braked, not coasting.

    Not acted on: a stall still collapses the shared rail and browns out
    the buck (this review rated it functional, the first marginal); a
    hold-up diode and bulk cap for U5 would fix it but is a design
    decision. Its firmware findings are firmware work, handled separately.

    **Decided: the stall brownout is accepted, not engineered out.**
    (Superseded by correction 17: the supply holds 29 V past 3.5 A, so a
    stall is an overshoot to the firmware's current cap, not a brownout.
    The reasoning below assumed the 1.8 A limit.) At
    first it looked like a hold-up stage needed sizing, which in turn
    needed a measurement of how the PSU limits (constant current,
    foldback, hiccup or latch). That measurement only matters if the
    board has to ride through a stall, and it doesn't: the brownout is
    a safe, self-limiting stop. Reasoning (inferred, not measured):

    - Stall: VIN drops to about 1.8 A × 2.5 Ω + D8 ≈ 5 V, so VSW is
      ~4.5 V, under U5's dropout. The ESP32 resets (whether it reliably
      does at that level, rather than running on with U2–U4 under their
      4.5 V minimum, is for the deliberate-stall bench test), R8–R10
      hold the drive lines low, Q5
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
      run below their 4.5 V minimum. Q5's gate drive does *not* collapse
      far enough to stop it: at ~3 V on +5V the gate still sits at
      ~2.3–2.6 V, where a typical IRLZ44N passes the full 1.8 A. What
      stops the motor is the ESP32 resetting (R8–R10 then pull the drive
      lines low). With USB attached, or if its brownout detector doesn't
      trip, Q5 can instead sit half on and dissipate watts with no
      heatsink. Bench-tested both ways before relying on it (TODO).
    - If the PSU turns out to latch off rather than limit, the desk
      needs a power cycle after a stall, as the stock desk would.
    - Normal starts do not brown out. The PWM stage acts as a buck, so at
      low duty the motor can draw more than 1.8 A without the PSU
      limiting; a blocked rotor only reaches the 52 W limit above about
      40 % duty ((0.39 × 29 V)² / 2.5 Ω ≈ 52 W). Under heavy load
      while running (§2.4: the desk runs near the limit) back-EMF keeps
      VSW far above U5's ~7 V dropout.

    To be verified at bring-up instead (TODO bench step 8, a deliberate
    stall with the real board): the desk should stop, the ESP32 reboot
    once and come up idle, and the relays not chatter.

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
    in place, USB alone powers only the devkit, not this board's `+5V`
    (the GPIOs still drive into U2/U3; R14–R17 limit that, §4.5), and
    the devkit runs about 0.3 V below `+5V` (fine for the 1117).
    D3 is measured present: diode mode, pin 21 (red) to the 1117's
    input pin reads 0.3 V, open reversed. So IN-OUT is open and the
    seller's schematic is right on this point.

    U1's footprint outline and courtyard follow the seller's dimension
    drawing for this layout, not a measurement: board 27.94 × 57.15 mm
    (pins 1.905 mm in from each end), 63.39 mm with the module's antenna
    overhang past the pin-1 end, the module taken as an 18 mm WROOM-1.
    The USB-C sockets stick out a fraction of a millimetre past the other
    end (seen on the unit), so the courtyard allows 1 mm there. The
    previous courtyard was an estimate (antenna ~7 mm, USB ~2.5 mm). The
    header row spacing (25.4 mm) is confirmed: the unit seated in
    revision 1's headers.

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
    period", itself since replaced by a cap at every duty (correction 17,
    §7.2).
16. **Treated the current reading as unsigned.** U4 sits in the motor leg
    (§4.4), so its output reverses with direction, and `read_current_()`
    returns that signed value. The first firmware compared it directly
    against the limit-switch threshold (`< 0.10 A`), so every DOWN move
    read as "limit reached" on its first `RUNNING` tick. All thresholds now
    compare magnitudes. The telemetry stays signed, since the sign shows
    direction.
17. **Took the supply's 1.8 A label for a current limit.** §2.4 inferred
    from the label that the PSU current-limits at 1.8 A, and the design
    leaned on it: the supply was the collision protection (CLAUDE.md
    invariant 3), so the firmware capped current only at partial duty,
    read a stall as current pinned near 1.8 A and defaulted
    `stall_current` to 1.7 A. U4 was the ±5 A part, power tracks were
    sized for 1.8 A, no fuse was fitted on the same grounds, and a hard
    stall was expected to collapse VIN and brown the board out
    (correction 14). The first measurement on the desk (§2.4) read
    3–3.5 A raising at 29.0 V. That firmware would have failed every
    raise: its cap held the duty below the running current until the
    ramp's stall rule faulted. Now U4 is the -20A part, power tracks are
    1.35mm, and the cap runs at every duty, 5 A by default; a stall is an
    overshoot to the cap, not a plateau (§7.2). Correction 4's conclusion
    stands for a different reason: the firmware's cap, not the supply,
    keeps the bridge away from locked-rotor current, and correction 15's
    "pinned at the supply limit" rule is gone. Should have been: measure
    the running current before building on the label. It takes a meter
    in series with a cord.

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
| 3x SB560 Schottky | motor freewheel (D1), buck catch diode (D7), reverse-polarity series diode (D8) | <€1 |
| 330 µH power inductor | L1, buck. Through-hole toroid or drum core, rated ≥ 1 A. Not an axial colour-ring choke. TI's requirement is 1.15 × I_load at 52 kHz, and `+5V` draws about 0.4 A (devkit with WiFi, one relay coil, U4), so 1 A is over 2× margin. A 3.5 A figure circulated for a while, unrecorded. It would mean not saturating up to U5's switch current limit in a short or at hot-plug, which the datasheet does not ask for and its own listed parts don't meet. Chosen: Ferrocore `DPT330A3` (TME; datasheet `dpt_b.pdf`: vertical toroid, two flying leads, 3 A max, 0.19 Ω max, ±20 %, ⌀16.5 × 9 mm max; ~30 mW copper loss at 0.4 A). `DPT330A1` (1 A, 0.44 Ω, ⌀15.5 × 8.5 mm) also meets the requirement; the A3 costs 1 mm of diameter for 3× the margin, which also covers most of the short/hot-plug case the 3.5 A figure was about. The datasheet defines neither what limits the rated current nor a lead pitch. The leads are bare wire off the winding, so the footprint sets the pitch and the leads are formed to it. The Fastron `09HVP-331K-50` (1.28 A) was preferred but had no stock and a 500 MOQ | €1–3 |
| 2x 1N4148 | relay coil flyback diodes (D2/D3), DO-35 | <€1 |
| ACS712ELCTR-20A-T (bare SOIC-8) | bidirectional, ±20 A — see §4.4/§6.5; soldered straight onto the board, its two caps (C2/C3) beside it. Alternative: 10 mΩ shunt + INA240, similar cost | €2–5 |
| LM2576HVS-5.0 buck | **must** be the true HV variant (60V input) — see §6.1/§6.5; SMD (TO-263-5): the THT HV part is not sourceable at hobbyist quantities | €6–9 |
| TVS 36 V bidirectional, P6KE36CA (DO-15) | D4 — no fuse fitted, see §6.1. A 1.5KE (DO-201) does not fit the footprint | <€1 |
| TVS 6.8 V bidirectional, P6KE6.8CA (DO-15) | D9, across +5V: clamps 29 V reaching the rail until it fails short, see §6.5 | <€1 |
| BAT85 Schottky (DO-35) | D10, U2's timing node to +5V, see §4.5 | <€1 |
| Passives | resistors, caps | €4–8 |
| 6x 2-position screw terminal | 2.54mm pitch, board-side termination (TB1–TB6) — see §6.4. Degson `DG308-2.54-02P-14-00A(H)`: 6 A (UL) / 8 A (IEC), so TB4/TB5 at 3.5 A and the 5 A cap are fine. Clamping range 0.5–1 mm²; thinner pigtail wire needs a ferrule or a folded-back end | €2–4 |
| Mini-Fit Jr. housings + terminals | 2 mating pairs, each now on a short pigtail off the board rather than a board-mount connector — see §6.4 | €3–6 |
| PCB, 100×100mm 2-layer, from a fab (revision 2) | laid out, not yet ordered — see §6.5 | €5–10 |
| **Total** | | **€25–100** |

Phase 2 adds ~€15–25 for a VL53L1X carrier and bracket. Sourcing detail
below (§6.6).

### 6.1 Voltage, not current, is the constraint

The rail is 29 V nominal, 30 V unloaded. Anything in the motor path or the
buck input needs headroom above that. Common traps:

- BTS7960 / IBT-2: spec'd 5.5–27.5 V. Out of spec.
- VNH5019: 5.5–24 V. Out of spec.
- MP1584 / Mini-360 buck modules: top out ~28 V. Marginal at best.

No fuse is fitted. The supply has its own overcurrent protection (above
4 A, its form unmeasured, §2.4), which covers a short on the 29 V side. A
board fuse would have to pass the motor's 3–3.5 A and the 5 A cap's
transients, so it would blow only on faults the supply already catches,
and it is one more embedded part to replace. A FET failed short leaves
the relays: released, both winding ends sit on VSW (brake), and a move
faults in `SETTLING` (§6.5). The OEM desk never had a fuse either. D4
(P6KE36CA, 36 V bidirectional TVS, 30.8 V standoff above the 30 V
unloaded rail) is the transient protection.

D8 (SB560, the reverse-polarity series diode) carries the supply
current: at roughly 0.5–0.6 V and 3.5 A, about 2 W while raising.
SB560 datasheets give 25–40 °C/W junction to ambient depending on the
maker, so a 50–80 °C rise if a raise lasted long enough to reach steady
state: hot, but inside a Schottky's usual 125–150 °C junction limit
(inferred). A full-travel raise takes ~20 s and the manual's limit is
2 min; bring-up checks how warm it gets (TODO.md).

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
would otherwise dissipate ~0.4 W at 3.5 A. This design drives Q5 from a
discrete BC337/BC327 push-pull (not an IC — see `schematics/gen/symbols.py`),
fed 5 V through the AND gate output, with R21 (10 Ω) in series at its
output: an emitter follower driving Q5's ~1.7 nF gate (48 nC max) down a long track can
ring, and the resistor damps it (and is the place to tune it on the
bench). R13 (10k) bleeds the gate. Avoid the ubiquitous IRF520 "MOSFET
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
- **Contact rating** — the SRD's 10 A / 28 VDC is its Form A (NO-only)
  figure; Form C, as fitted, is 7 A / 28 VDC resistive, 3 A inductive. The
  29–30 V rail is just over that, and the 3–3.5 A of a raise (5 A at the
  cap) over the inductive figure; acceptable only because contacts are cold-switched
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
22 AWG gives a tidier result; 2 m at 3.5 A drops about 0.3 V (18 AWG) to
0.75 V (22 AWG) round trip.

Build any extension by **matching wire colours end to end** rather than
trusting circuit numbering. One reversed pair swaps the rails.

**The board itself doesn't carry a Mini-Fit connector at all.** Each side
(motor housing, handset) terminates on the board in a 2-position screw
terminal instead (TB1, TB2, TB4, TB5, 2.54mm pitch; no crimp tool needed
for board assembly). TB3/TB6 are the same part, for the ToF sensor. A short pigtail, crimped
separately on the bench, carries each pair from its screw terminal to the
actual Mini-Fit half (still needed, still built exactly as described
above) that mates with the cable. One extra connection point per circuit
versus terminating the Mini-Fit directly at the board edge, traded for
never needing a crimp tool during board assembly or rework.

### 6.5 This design is deliberately all through-hole

A hand-soldered 2-layer fab PCB (`schematics/desk.kicad_pcb`), 100×100mm,
laid out but not yet ordered (see "Revision 2 layout" below).
Through-hole only, because there was no reflow equipment when the parts
were chosen. Every substitution on this revision should preserve that, not
just match electrically.
Substitution criterion is the **package**, not just the part:

| Part | Through-hole option |
|---|---|
| 74HCT123 | `74HCT123N` / `CD74HCT123E`, DIP-16, socketed |
| 74HCT08 | `SN74HCT08N`, DIP-14, socketed |
| BC337 / BC327 | TO-92 (already through-hole) |
| IRLZ44N | TO-220 |
| 2N7000 | TO-92 |
| SB560 | DO-201AD axial |
| TVS 36 V | `P6KE36CA`, DO-15 axial (a 1.5KE's DO-201 body does not fit the footprint) |
| Coil flyback | `1N4148`, DO-35 |
| SRD-05VDC-SL-C relay | bare relay, TO-5-ish THT (EN50005/Form C) |
| ACS712 | none: bare SOIC-8, soldered straight onto the board (below) |
| ESP32-S3-DevKitC | devkit module, socketed with 0.1" pin headers |

U2 and U3 are socketed: sockets cost pennies and make a wrong or dead
chip a swap instead of a desoldering job.

**U5 (buck regulator) is the first deliberate exception.** The true
through-hole HV buck (`LM2596HVT`/`LM2576HVT`, TO-220-5) turned out to not
practically exist at hobbyist quantities anywhere checked — Reichelt, TME,
Mouser, Farnell direct, and Farnell-via-sinuss.nl all came up empty or
unconfirmed for the T-suffix part specifically. The
real, in-stock option is `LM2576HVS-5.0/NOPB`, S-suffix, **TO-263-5 SMD**.
This doesn't violate the "no reflow" reasoning, though: TO-263-5 is 5
large gull-wing leads at roughly TO-220 pitch plus a thermal tab, one of
the more hand-solder-friendly SMD packages that exists — no hot air or
reflow needed, just a bit more dwell time on the tab. Checked directly
against TI's own datasheet: TO-220-5 and TO-263-5 share an identical pin
table, so this was a footprint-only change, no rewiring.

**U4 (ACS712, `ACS712ELCTR-20A-T`, §4.4) is the second.** It only comes
as SOIC-8 (the pin-identical ACS724xLCTR-05AB is nearly unsourceable as a
bare chip). It sits straight on the board, not on a SOIC-to-DIP adapter:
its pins 1–4 carry the motor current, 3–3.5 A raising and up to the 5 A
cap, and an adapter's traces (unknown width, half the current each) and
header pins would be the narrowest copper in the motor path. On the board
the 1.35mm power tracks reach pads 1 and 4 directly, and pads 1–2 and 3–4
are joined by pad-width links (the chip joins each pair internally too).
SOIC-8 at 1.27mm pitch is hand-solderable with a fine iron tip: tack one
corner, check alignment, solder the rest, wick any bridge, and check pads
2–3 (MOT_2 to K2_COM, a bridge there bypasses the sensor) in particular.
A bare chip needs the two parts a carrier board would provide, per Allegro's
application circuit: a VCC bypass (C2, 100n) and a FILTER cap (C3, 47n,
~2 kHz with the internal ~1.7k) - see NETLIST.md.

A hot-air station and a hot plate are on order (not yet used). They
make U4 and U5 easier to solder and rework, but they are not a reason to
re-lay out revision 2, which stays through-hole. For a future revision, SMD
passives and logic become an option, and a smaller board with them, but
the drive parts (IRLZ44N, SB560, the relays, the screw terminals) stay large for
their current and heat, not their soldering.

**Revision 2 layout.** A 100×100mm fab board (99.9mm a side, inside
JLCPCB's cheapest size tier). It needs the room for two things: the 1mm
29V-to-logic clearance (*Fab rules* below), which pushes logic tracks out
of the power area, and assembly room: part courtyards keep at least 1mm
apart, 1.5mm under the devkit, for soldering and probing.
The devkit sits in the top-left corner with its antenna hanging past the
left edge, so nothing on the board is near the antenna and no board area
is lost to a copper-free strip. Its USB-C sockets then face into the board,
about 58mm from the left edge, 13–15mm above it on the headers; only tall
parts could block a plug there, so the lane in front of them holds only
low ones (that resistor block and tracks). A 4mm channel above the devkit's top header
row carries the tracks from that row to the terminal blocks. Design points, and
why:

- *Low parts sit under the devkit.* U2, U3 (socketed DIPs), horizontal
  resistors and ceramic discs sit between its header rows. The devkit
  footprint's courtyard covers only the two header strips and the antenna
  end, so DRC allows this. Height budget: 11.2mm from board to devkit
  underside, measured on the female headers in hand (no spacer), so parts
  there must stay under ~10mm. A socketed U2/U3 measures under 8mm. No copper pour under the antenna, and none from
  its tip to the board edge it points at or over the first header row either
  (`reroute_pcb.py` extends the footprint's keepout), and none in a strip
  under 12mm wide between the antenna and a side edge, which would only be
  a ground arm alongside it. With the antenna past the left edge, that
  leaves a ~3mm strip along the left edge, over the first header row, up to
  the top edge. That row's pins, 1 (3V3) and 44
  (GND), get no copper on this board: they are joined to their duplicates
  (2; 22, 23, 24) on the devkit itself, which the footprint declares as
  jumper pad groups, so the schematic wires them and DRC counts them as
  connected. Under the devkit sit U2, U3, their
  own parts (C1, C6, C7, R7, D10) and DIR_A's pair (R15, R8), at least
  1.5mm apart. The other drive-line resistors (series R14, R16, R17,
  pull-downs R9, R10, R12) and R18 sit flat beside the devkit's USB end.
  R15 and R8 stay inside because DIR_A_IO comes from the far end of the
  bottom header row: routed out to the block, it crossed U3's gated PWM
  output and cost a via.
- *Two-lead parts lie flat*, so every diode's band stays visible at
  assembly: 7.62mm pitch for resistors and 1N4148s, 12.70mm for SB560s,
  10.16mm for the TVS.
- *Insurance footprints.* A few footprints are left unpopulated (DNP), so
  a later finding is a solder job instead of a new board. A design review
  aimed only at what would force a respin found nothing; these cover what
  only the bench can settle. R25/R26 are I2C pull-ups, if the ToF module's
  own are too weak down the leg. C12 sits across the motor pair at TB4, for
  EMI or relay arcing; 10n at most, since MRET swings 0–29V at 20 kHz and
  Q5 hard-charges it every cycle (100n would add ~0.84 W in Q5). J5 breaks
  out GPIO1, GPIO8, GPIO11–14, +3V3, GND and +5V: once the devkit sits in
  its headers its own pins can't be reached. +5V is last, beside GND, so
  a slipped jumper can't put 5V on a GPIO or 3V3. It is for small loads
  only: +5V is also U4's ratiometric reference. R27/R28 divide WDOG by 3/2 into GPIO6, for a boot self-test
  of the watchdog: R7 open, C1 shorted, or D10 shorted or leaking holds
  WDOG high after the first kick, and nothing else would notice. Never
  R27 without R28: 5V would reach GPIO6 through 10k. GPIO6 stays an
  input: driven high with U2 out of its socket, it would hold WDOG up
  through R27 against R18's 100k. Two are fitted. R24 is a wire link between the buck's output and
  +5V: lifted, U5 can be proven alone
  before anything else sees its output, or +5V fed from a bench supply.
  R22/R23/C11 divide VSW by 11 into GPIO7 (ADC1): the supply folding
  back or tripping shows there, independently of U4 (§7.2). Fitted rather than left for later because R22 without
  R23 would put 29V on GPIO7 through 100k. J5 stands between K1 and K2,
  the only spot with room for a label beside each pin.
- *Footprints match what is fitted.* U2/U3 are on `_Socket` footprints,
  whose courtyards are the socket bodies, so DRC keeps neighbours clear of
  the socket rather than the bare DIP; U4 is the stock SOIC-8. C5 is on the 10mm/5mm footprint of
  the part bought (Samwha `RD1V477M10016BB`, 10×16mm).
- *Fab rules.* Signals are 0.3mm at 0.2mm clearance with 0.8/0.4 vias
  (`desk.kicad_pro`); at mill rules (0.5/0.4) no track fits between two
  2.54mm-pitch pins, so every header row and DIP becomes a wall. The 29V
  nets (VIN, VSW, MRET, MOT_1, MOT_2, U4's leg, /SW) are the "Power"
  netclass: 1.35mm tracks (~15°C rise at 3.5A, IPC-2221 external 1oz;
  1.4mm and wider leave MOT_1 unroutable past U4), 1.2/0.6 vias (a 0.4mm
  drill is marginal at motor current) and 0.5mm clearance, because a solder bridge from 29V to +5V would
  take out the ESP32, U2, U3 and U4; 0.5mm is the most the terminal
  blocks' own 0.54mm pin gap allows (KiCad applies it pad to pad within a
  footprint too). Between a 29V track or via and a logic pad, or a logic
  track or via and a 29V pad, it is 1.0mm (`desk.kicad_dru`): every pad is
  hand-soldered, and a joint that spreads reaches 0.5mm sooner than it
  reaches a neighbouring pad. The rule checks tracks, vias and zones; pads
  inside one footprint keep their own pitch, which is why Q5 has narrowed
  pads (1.04mm gate to drain, at the cost of a 0.2mm annular ring across
  the pitch). GND is exempt, for room: a bridge from VIN, VSW or a motor
  wire to GND only trips the supply's overcurrent protection. One from MRET
  bypasses Q5, so the move runs at full voltage with no soft start or
  current cap: MRET tracks keep 1.0mm from GND pads too
  (`mret_to_gnd_pad`), while MRET pads keep 0.5mm from the GND pour. The
  firmware catches a bypass as well: current during `SETTLING`, with the
  FET still off, faults (and, over 1 A in `SETTLING` or the `DECAYING` that
  follows, which only a bypass reaches, refuses every move until reboot), though the relay then breaks the motor
  current on release; a lightly loaded descent
  draws too little to be seen. U5's VSW and switch pins are 0.6mm apart by the package; a
  bridge there, a shorted switch or an open FB joint would put 29V on
  +5V. D9 (6.8V TVS) clamps it at ~7–8 V until the supply's current makes
  it fail short (seconds at most, inferred), leaving +5V at 0 V. That keeps 29 V off
  Q5's gate and the devkit's regulator; U2, U3 and U4 sit above their
  7–8 V absolute maximum meanwhile, so replace them after D9 has shorted.
  A fuse in U5's input would shorten that, not lower it: +5V would still
  reach an estimated 7.5–8.5 V while a 500 mA fast fuse clears, and it
  would cost an input capacitor after it and a blown fuse on any
  +5V short at bring-up. +5V is 0.8mm. `/WDOG` and U3's outputs keep 0.5mm
  from the ungated drive nets and the +5V and +3V3 rails (§4.5), since a
  bridge to either holds the watchdog open; against every net, U3's pin
  rows become walls and the board does not route. Nothing threads Q5's gate-side
  pad gap (0.6mm from the gate pad); both are `desk.kicad_dru` rules the
  router also routes to. The board rules sit at
  or above JLCPCB's (copper-to-edge 0.3, hole clearance 0.25, hole-to-hole
  0.5, via ring 0.15), so `make check` catches a regression.
  `reroute_pcb.py` routes to the project's rules, with Freerouting's SMD
  fanout off (it put a via beside U5's pins). Freerouting can count a
  GND connection the pour completes as unrouted, so after a reroute with
  `--allow-unrouted`, `make check` (DRC) decides whether anything is left.
- *Buck and ground.* D7's cathode sits next to U5's pins (TI's layout
  guidance), C4 as near as the parts around it allow, and /SW is 1.35mm (1.1mm for 3mm beside U5) on F.Cu only: a via in the switch node
  is inductance in the fast-edge loop. `reroute_pcb.py` gives /SW its
  own netclass restricted to F.Cu, so Freerouting cannot add one. D7's anode, lying flat at 12.7mm, is ~14mm
  from C4's ground; flipping D7 would only move the long leg onto /SW, and
  C4, L1, D1 and U5's tab leave no spot nearer, so that loop (~100mm²)
  stays, acceptable at the LM2576's 52kHz. FB taps +5V at D9, ~14mm from L1, rather than at
  C5 (the fixed-5V part's divider is internal and low-impedance; ~7mV extra
  ripple estimated). U5's tab connects solid (it carries the heat and is
  soldered with hot air). Hand-soldered ground leads go through spokes:
  U5's pin 3 (the tab is the same node), Q5's source, TB5's ground and
  C4's ground, since a lead soldered into two solid pours is the classic
  cold joint, and 0.5mm spokes under a millimetre long carry 3.5 A. DRC requires two per
  layer, but counts a spoke into a pour fragment that hangs off the pad
  alone, so a pad can rely on fewer (TB5's ground and Q5's source among
  them); still ample at 3.5 A. Q2.1, U1.24, U2.1, U2.6, U2.14, C1.1, C6.2, R12.2 and TB2.2
  connect solid only because on one layer their spokes
  would reach nothing but a small island, or fewer than two would fit. The
  two GND pours are stitched with vias on a 5mm grid, none inside a pad (an
  untented via in U5's tab wicks solder from the joint). C8 sits in the
  channel above the devkit's top row, ~4mm of track from GPIO2's pin, as
  the ADC's sample-and-hold reservoir. D1 lies with its
  anode toward Q5, so Q5's drain reaches it by a ~12mm track rather than
  by way of the relay contacts, and C10 (1µF ceramic) sits at D1's
  cathode: the motor PWM's fast edges close their loop there rather than
  through C4 across the board.
- *Vias 1mm from other nets' pads.* Every pad is hand-soldered, and a via
  tent can fail or come out thin; a generous joint then reaches the via.
  `desk.kicad_dru` makes DRC enforce it. Freerouting has no such rule, so
  `reroute_pcb.py` gives it via padstacks inflated by the difference (and
  sets each via back to its real size after import, since KiCad keeps the
  inflated one) and the stitching grid skips spots that close. The 29V-to-
  logic rule above it gets as a class-pair clearance.
- *Terminal labels and revision mark.* Six identical blocks, and 29V on
  TB1/TB2/TB3/TB6 kills the board, so each block says what its pins carry,
  left to right as seen from the top ("+29V GND", "M2 M1", "GND 3V3",
  "SDA SCL", "HB HA"), centred on its own pins. TB4's order is free: the
  pigtail follows the label. The 2mm between the top
  row and the devkit header is there for those labels. A label (or a
  terminal block's reference) may displace a GND stitching via. "desk-retrofit
  rev 2" on the back silkscreen tells this board from the first one (on
  the front it always ended up beside some reference and read as one).
  All text is 1.0mm high with a 0.16mm stroke, JLCPCB's minimums. D4's
  "K" moves to the fab layer: it's a bidirectional TVS. A reference may
  displace a stitching via rather than end up under its part. Where neither
  works it goes under the body, readable at assembly. A reference must sit
  0.5mm nearer its own part than any other, so in the resistor grid under
  the devkit most go under their bodies.
- *Two silkscreen warnings accepted.* Both are U1's outline, which runs
  past the left edge with the overhanging antenna; silk past the outline
  is normally just clipped (assumed, not confirmed with the fab). JLCPCB
  publishes no silk-to-edge rule (checked 2026-12-07; only pad-to-silk
  0.15mm and copper-to-edge 0.2mm).
- *Tooling.* `gen/sync_pcb.py` does "Update PCB from Schematic" from the
  command line; `make check` runs `drc_check.py`, which fails on
  anything but silkscreen, schematic parity included (the check whose
  absence let revision 1 ship with 42 dead pads, §5 item 14).
  `gen/place_refs.py` puts each reference beside its part: clear of pads
  and other silkscreen, nearer that part than any other, and not under a
  body, where it can't be read once the part is fitted, and off vias
  (the hole breaks the printed text). It also places the terminal labels
  and the revision mark, so it runs after `reroute_pcb.py`, once the
  stitching vias exist.
- *Copper added by hand after routing.* `reroute_pcb.py` strips every
  track, via and zone, so a reroute loses these and they go back by hand
  before `place_refs.py`:
  - MRET's F.Cu run from Q5.2 to D1.2, over Q5.3 at 1mm. Freerouting
    wrapped it round Q5.3 at 0.5mm; `mret_to_gnd_pad` flags that again.
    The GND stitching via the reroute puts at (35.65, 88.65) moves up
    0.2mm to clear it.
  - A via beside C12.1 for MOT_1, whose only layer change was otherwise
    C12's empty hole (C12 is DNP); a second MOT_2 via beside the first; a
    via beside R22.1 for VSW, which otherwise reached C4, D4 and U5 only
    through R22's lead hole. K2_COM keeps one via: a second finds no room
    clear of Q5's gate and ground tracks.
  - VIN and VSW copper areas on both layers at D8, which dissipates
    ~2 W raising (§6.1) with otherwise only 1.35mm tracks to sink it.
    The reroute's GND stitching vias inside the VIN area, at (50.65,
    103.65), (55.65, 103.65) and (55.65, 108.65), are deleted: each holed
    that copper, and reached the pour only through a narrow neck.
- *3D models, for the render only.* KiCad 10 names models it doesn't ship
  for the Hongfa relay, the Xinya terminal block and the Vishay toroid, so
  the board overrides them per footprint: the Sanyou SRD model for K1/K2
  (the fitted Songle SRD-05VDC-SL-C is the same SRD body; offset −2/−6mm onto the
  Hongfa pads), the Phoenix MPT 2.54mm block for TB1–TB6 (same pins and
  outline), and `schematics/3dmodels/` for L1, a plain ring at the
  DPT330A3's 16.5 × 9mm. U2/U3 show their sockets with the chip lifted
  4mm, onto the socket model's top. The overrides live in the board file, so
  `sync_pcb.py` drops them for any footprint it swaps or `--refresh`es.

This placement does not suit a single-sided milled board: with pads made
bottom-only and top-side runs turned into wire jumpers it routes, but needs
39 jumpers, too many to hand-wire reliably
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

Working pattern, per checked availability:

- **Reichelt** — jellybeans and basic semis: resistors, caps, diodes
  (1N4148, SB560, TVS), 2N7000, IRLZ44N, screw terminals. The logic must
  be HCT, not HC (3V3 inputs at a 5V supply, §5 item 14): `74HCT123N` /
  `CD74HCT123E` and `SN74HCT08N`; check each supplier's stock for the HCT
  part specifically.
- **TME** — the `LM2576HVS-5.0/NOPB` SMD buck (§6.5 - the through-hole
  HV buck isn't practically available anywhere at hobbyist quantities)
  and `ACS712ELCTR-20A-T`. Relays: the bare Songle `SRD-05VDC-SL-C` is a
  module-market part most distributors don't stock; TME's Omron
  `G5LE-1-5VDC` listing delivered 12V-coil parts (SHOPPING_LIST), so check
  the coil voltage printed on the relay, not the bag. **Mouser isn't
  needed** for the current design.
- **Modules** (ESP32 devkit, etc.) — TinyTronics (Ede), Kiwi Electronics,
  Opencircuit (Zaandam) or Antratek.

Substitutes worth recording:

- **IRLZ44N** → any 55–60 V logic-level N-channel in TO-220. Check **Qg and
  VDSS**, not Vgs(th) — see §6.2.
- **74HCT08** → 74HCT00 with inverted logic, or 74HCT11 triple 3-input AND
  (HCT, for the same 3V3-input reason).
- **ACS712** → 10 mΩ shunt + INA240 (in the motor leg, not the FET return -
  same reasoning as §4.4), but INA240 is SOIC-8 too, soldered on the board like U4 (§6.5).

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

What ESPHome earns: OTA, logging and Home Assistant
integration. Inheriting `cover::Cover` makes the desk a first-class HA
entity with open/close/stop and no glue. Position comes with phase 2 (§7.3).

### 7.1 Structure

```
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

A FreeRTOS task pinned to **core 1**, ticking at 200 Hz via `xTaskDelayUntil`.
ESP-IDF runs its WiFi task on core 0 at a higher priority, where a WiFi
burst could delay a tick; core 1 holds ESPHome's loop task at priority 1,
which this task pre-empts. Each tick reads current, runs the
state machine, updates PWM duty, and *then* kicks the watchdog — after a
completed iteration, never on a timer.

States: `IDLE → SETTLING → RAMPING → RUNNING → STOPPING → DECAYING → IDLE`,
plus a latched `FAULT`. Relay writes are legal in `IDLE` only, and every
direction change routes through `SETTLING`. Enforcing that structurally is
what stops a future refactor quietly switching a relay under load.
`apply_relays_()` refuses (and logs) a write from any other state.

**`DECAYING` enforces §4.5's sequencing rule**: Q5 off *and* current
decayed (`settle_ms`, 50 ms) before any contact moves. Every exit passes
through `DECAYING` (FET off, relays held for `settle_ms`) and then `IDLE`,
which is what releases the relays. A fault turns the FET off at once, waits
in `DECAYING`, releases in `IDLE`, and only then latches into `FAULT`. So
`FAULT` always holds the relays released (brake), rather than writing them
itself.

**Ramp-down starts from the present duty.** `STOPPING` steps down from the
duty it found at the full-scale slope (100% per `ramp_down_ms`), so a short
tap never steps up before stopping, and a short move stops sooner.

**Current zero is measured, not assumed.** The ACS712 is ratiometric: its
0 A output is VCC/2, and VCC is the 5 V buck rail (±5%), so the nominal
2500 mV can be off by ±125 mV, which is ±1.25 A. That is larger than the
0.10 A limit-switch threshold. `IDLE` therefore tracks the zero with a
moving average (~0.3 s time constant), starting 0.5 s after the relays
release: U4 sits in the brake loop, so a coasting motor's brake current
runs through it until then.
Each move re-measures it in the second half of `SETTLING` (relay on, FET
off, current zero by construction) and restores `IDLE`'s value when it
ends. An energised relay's stray field on U4 (single Hall element, ~0.08 A
per gauss at 100 mV/A) and its 71 mA coil load on the 5 V rail each shift
the zero by an amount the 0.10 A end-stop threshold has no room for: read
as current, a shift above it would hide the open limit switch until the
travel timeout (inferred, not measured). The shift is bounded by
`SETTLING`'s own 0.3 A check.
If the zero drifts more than ±350 mV from 2500 mV, the firmware faults
instead of following it. The budget, at the sensor side of the divider:
the rail ±125 mV, U4's own offset ~±40 mV, a 5% R1/R2 ratio ~±83 mV and
the ADC's ±50 mV at the pin (S3 datasheet, 12 dB), ±75 mV here, ~323 mV
in all; a tighter window would lock an
in-tolerance board out of every move. Three failed ADC reads in a row
(15 ms) also fault: a failed read returns the last value, and a frozen
current would blind the cap and the stall and limit rules. Past that point the
sensor or its supply is broken, and a zero that far off could hide a stall.
The zero is also measured from 64 samples at boot and when a fault is
cleared, so no move runs on the 2500 mV guess or on a zero just rejected. Sensitivity (100 mV/A) is ratiometric too, and is
scaled by the measured zero over 2500 mV: that tracks the buck rail's ±5%
(and USB-only power near 4.7 V). The ADC's own offset error (~±20 mV at the
pin, ~±30 mV at the sensor) skews that factor by only ~1%. Each current
sample averages 8 ADC reads, and the filter behind the stall, end-stop and
decay checks runs on the signed current, its magnitude compared: filtering
the magnitude would rectify noise into a floor above the 0.10 A end-stop
threshold.

**The firmware caps motor current at every duty.** The PWM stage acts as
a buck: a blocked motor draws about 11.6 A × duty, and the supply holds
its voltage well past the 3–3.5 A of a normal raise (§2.4), so nothing
else bounds it short of the supply's own trip. The cap is
`stall_current` (5 A by default) raising and `stall_current_down` (2 A)
lowering, which draws 0.5–0.7 A: one cap for both would let a descent push
7–10× its running current into an obstruction, and down is the direction
where that obstruction is likeliest a body (APPENDIX §1.1). When the
unfiltered current reaches the cap, the duty is cut by cap / current, by
at least 10%, and to no more than cap × 2.5 Ω / 29 V (~0.43 at 5 A, ~0.17
at 2 A), where a blocked motor draws exactly that current whatever the
supply does. On a supply that
holds its voltage the two agree for a blocked motor; the second covers
one that folds back, where lower duty would mean *more* motor current.
In `RAMPING` the cap holds the duty there; in `RUNNING` the same cut
hands the move back to `RAMPING`, which ramps up again once the current
drops. `STOPPING` turns the FET off at once (a blocked desk needs no
soft stop). An obstruction then meets the cap, plus one tick's overshoot:
raising, at 5 A, roughly 1.5× the current of a normal raise, where the
stock desk has no bound short of the supply's trip. C4's ripple current,
I·√(D(1−D)), reaches ~2.5 A rms at the cap (5 A at duty 0.43) and
~1.75 A rms through a loaded ramp (3.5 A at duty 0.5), against its
0.88 A rating. That rating is a steady-state heating limit; a ramp lasts
half a second and a stalled ramp a few seconds, against a can's thermal
time constant of minutes (inferred), so C4 warms by a degree or two. A
long hold at the cap would be different, which the stall rule below
prevents.

**Stall detection is an interim rule.** A move faults once it has spent
`stall_ms` in all (300 ms, 60 ticks, by default) held by the cap: filtered
current at 90% of it or more, or, while the duty climbs back from a cut,
at half of it or more and over 1.25× the move's running current (`|I|` in
`RUNNING`, low-passed over ~100 ms). Not just ticks at the cap: after each
cut the duty climbs back for several ticks before the next, so a blocked
motor is at the cap about one tick in six, and a warm winding (~3–4 Ω
against the 2.5 Ω the cut assumes) sits well under it meanwhile. A motor
that was moving returns to its running current after a cut, and raising
runs at 3–3.5 A, above half the 5 A cap: half alone would count the whole
~57-tick climb back after one passing peak, and two peaks would fault a
free raise (simulated, not measured). The running-current term makes a
passing peak cost a tick or two. A motor blocked from the start never
reaches `RUNNING`, so for it half the cap alone applies. Per move
rather than per spell: a stall in `RUNNING` overshoots to the cap within a
tick and lands in `RAMPING`, and an obstruction that keeps giving way
would otherwise cycle cap, ramp, full speed, cap until the travel
timeout. A ramp whose duty has not reached a new high for `stall_ms` +
`ramp_up_ms` (800 ms) also faults: the cap holds a blocked motor's duty
down, while a heavy raise at the cap as it accelerates keeps gaining. A
blocked motor faults about 300 ms after its current first nears the cap,
at any winding resistance from 2.5 to 4 Ω (simulated, not measured). A
raise held at the cap while it accelerates counts too, so one that takes
300 ms to get up to speed faults. Known weaknesses:
- The 5 A default sits ~1.5 A above the measured running current, which
  is not steady and peaked above 4 A on the meter's MAX hold (start-up
  included). The cap reacts to single unfiltered samples, so commutator
  ripple and load variation decide the real margin. A raise that touches
  the cap drops to duty ~0.43, below its back-EMF: it coasts for a moment
  and must regain its earlier peak within the rule's time, or it faults
  (reasoned, not measured). A raise whose filtered current sits at 4.5 A or
  more (90% of 5 A) for 300 ms in all also faults. Bench step 7's logged
  currents set `stall_current` and `stall_current_down`.
- How hard 5 A pushes on an obstruction is inferred from current, not
  measured as force.

Both get settled by the current traces in §8.2. Those traces are also the
prerequisite for the dI/dt-against-baseline detector that APPENDIX §1.1
recommends, which is what should eventually replace this rule.

**A move that sees no current is not repeated blind.** A move that ends
at a limit (current collapsed, `RUNNING`) without ever having seen 0.35 A
ran into an end stop, or into a sensor reading 0 A whatever flows (U4
stuck at its zero, which the zero-range check cannot see). So does a tap
released at half duty or more without having seen 0.35 A (reasoned: any
connected motor draws that by then). 0.35 A sits above the 0.3 A a residual
reading may show (`SETTLING`'s check) and 0.15 A under lowering's
0.5–0.7 A. The next move that way is refused
until one the other way has seen current: at an end stop that costs
nothing, and a dead sensor gets one uncapped pulse per direction instead
of one per press. With both directions refused (a dead sensor, or the
motor unplugged on the bench), only a reboot clears it. For 500 ms after a fault clears,
every request is dropped (and logged), so a worn rocker contact that flickers open
(the stop that clears) and shut (a new move) cannot drive straight back
into what caused the fault.

**The supply voltage backs up the stall rule.** VSENSE (R22/R23, VSW / 11
on GPIO7) is read every tick like the current. In any driving state, VSW
under `supply_fault_voltage` (20 V) for two ticks faults: the supply has
folded back, which while driving means a stall the cap did not stop (a
supply that gives up below the cap, or U4 failed), and unlike the
current it does not depend on U4, whose ratiometric zero sags with +5V
if the rail collapses. If the supply trips hard enough to collapse the
rail, the board browns out first, which stops the desk anyway. 20 V sits above U5's ~7 V dropout
and well below the ~29 V a running desk holds; the deliberate-stall bench
test (TODO) checks it. `IDLE` also refuses a move with VSW under the
threshold: with no motor supply (USB alone on the bench) a move would ramp
to full with no current and read that as a limit switch. A failed VSENSE
read faults like a failed current read; a channel that never set up
refuses every move.

**A late tick faults.** If more than 40 ms passed since the last rising kick
edge (the only edge that retriggers U2; eight ticks; the watchdog times out at
~100 ms), the hardware may already have cut
drive, and the next kick would restore the relay and PWM together. The check
sits right before the kick, so a stall anywhere in the iteration shows, and
both run in one critical section, so a stall can't land between them.
ESPHome's main loop shares this core, so its own flash writes stall the
task too: the safe-mode boot counter lives in RTC memory instead
(`desk.yaml`), which leaves an OTA (below) and, once after each OTA, the
rollback mark about a minute after boot. It is
timed by `esp_timer`, not `millis()`, which on the ESP32 is the FreeRTOS
tick count and can lag the stall it should measure. A stall in `IDLE` or
`FAULT` is harmless and restarts the timing, so it isn't blamed on the
next move's first tick. The `IDLE` tick that would energise a relay waits
one tick if the gap since the last rising kick is already past 40 ms: its
own kick would otherwise be late and fault a move that never drove.
Unless the iteration started in `IDLE`/`FAULT` (relays already released),
the task faults first (FET off) and holds kicks until an `IDLE` tick has
released the relays. With no kicks the watchdog trips anyway, so drive is
off on both sides until the state machine and the hardware agree.

**The watchdog tests itself at boot, if R27/R28 are fitted.** With
`watchdog_readback_pin:` set, the control task reads WDOG (× 2/3) before
its first tick: low with no kick, high after two kicks, low again within
200 ms of the last rising edge. Relays are released and the FET off, so the
trip changes nothing. It catches WDOG held high for good (R7 open, C1 or
D10 shorted or leaky, §6.5), which nothing else would notice until the hang
the watchdog should have caught. A failure refuses every move until reboot.
The measured timeout is logged with the config, with a warning under 60 ms
(the late-tick rule's margin; TODO bench step 2). Without the pin the test
is skipped: unfitted, GPIO6 floats and would fail it.

**End stops and reversals.** "Limit reached" needs the ~25 ms filtered
current under 0.10 A, so one low sample or a commutator-ripple dip can't end
a move partway. A new move waits `settle_ms` in `IDLE` after the release, so
the armatures land and the brake current falls before a contact moves again.

**Ticks don't bunch up.** After a stall shorter than the late-tick limit,
the task carries on from the current time instead of running the missed
ticks back to back, which would shrink the ~25 ms current filter to
microseconds and let one commutator dip read as an end stop.

**Duty cycle.** Drive time fills a 120 s bucket (the manual's 2 minutes
continuous) that drains at a ninth of real time while idle (10% on
average). A move starts only if the bucket has room for a whole
`max_run_ms`, so an accepted move is never cut short by it; otherwise the
request is dropped with a log line saying how long to rest. A reboot empties
the bucket.

**Stops that don't depend on the main loop.** Rocker release reaches the
task through ESPHome's main loop (a binary sensor's `on_release`). If that
loop stalls for 500 ms mid-move, the task ramps the desk down itself. An
OTA is different: its flash erase and writes stall the control task too, and
mid-move the hardware watchdog would then cut drive with no ramp. So the
start of an OTA ramps the desk down and waits for `IDLE` before the erase
begins, and no move starts until the OTA ends. This covers the `esphome`
OTA platform, which reports the start before it erases; `web_server` OTA
reports it only after its own erase has begun, so it isn't enabled.
`reboot_timeout` is off for both WiFi and the API: ESPHome's default
reboots after 15 min without either, which would stop a rocker move
abruptly and empty the duty-cycle bucket.
`on_shutdown()` stops the
motor and waits until an `IDLE` tick has released the relays before
ESPHome's own reboots (OTA, API or safe-mode restart). A crash, task-watchdog
reset or brownout skips it; the relays then drop at once.

**Config is checked against the board.** Relay and kick pins must be on-chip GPIOs
(the kick is written inside a critical section, where an I/O expander's bus
call can't run, and only on-chip pins have R8–R10's boot state) and can't be
`inverted` (inverted relay pins would make `IDLE` energise both coils: no
brake), nor GPIO39/40 (pulled up or driven at reset, invariant 4). The PWM
output can't set `inverted` (on the output or its pin), `min_power`,
`max_power` or `power_supply`: duty 0 must mean the FET is off in
`SETTLING`/`DECAYING`, and the stall rule assumes full duty reaches 1. It
must be `ledc` at 15–40 kHz: a main-loop output (`slow_pwm`, `template`)
would take `set_duty_(0)` from the control task only when the loop next
runs, and at LEDC's 1 kHz default the period is about the winding's L/R
(0.4–1.2 ms, inferred: APPENDIX §1.2),
so the averaged current sample lands at a random point of the ripple.
Ramps are at most 2000 ms (a soft start, not a slow mode: partial duty
loads C4), the ramp up at least 200 ms (faster, its duty steps are too
coarse for the current cap) and the ramp down at least 50 ms; `settle_ms`
is 50–500 ms (a reboot blocks ESPHome's loop for up to 4× it and an OTA
start for up to `ramp_down_ms` + 4× it, 4 s at the ceilings, against its
5 s task watchdog), `stall_current` and `stall_current_down` 0.5–8 A,
`stall_ms` 50–2000 ms,
`supply_fault_voltage` 8–26 V. `current_pin` and `supply_pin` are ADC1
GPIOs, neither inverted nor pulled, and a pin schema, so ESPHome's pin-reuse
check covers it. `RAMPING` is bounded by `max_run_ms`
like `RUNNING`. The API is encrypted and OTA needs a
password, both from `secrets.yaml`. If the ADC fails to set up, moves are
refused: without current sensing the ramp has no cap.

**Remote moves stop when the link drops.** A move started from Home
Assistant has no hold-to-run, so `desk.yaml` stops it when no
state-subscribed API client (Home Assistant) is left, whatever log viewers
stay connected, or when WiFi drops. A host that vanishes without
closing its connection is only noticed after the API's keepalive times
out, so such a move can run on to the end stop or `max_run_ms`
(`stop_move()`, which unlike a cover stop does not clear a fault). A move a held rocker drives carries on. Both rockers
held stops the desk, like the stock wiring, instead of the last press
reversing it. Both rockers reading held at boot is the handset's 3V3/GND
pair reversed on TB1/TB2: rest then reads as a press and a press as a
release, so letting go of one rocker while holding the other drives the
desk the way of the one let go, not the one held, and the disconnect stops
above see a rocker held and let a Home Assistant move run on. `desk.yaml`
then sets the component's handset fault, which refuses every move, Home
Assistant's too, until rewired and rebooted, and ends one under way.

**Only a fresh press moves the desk.** The rocker sensors set
`trigger_on_initial_state: false`. Otherwise a rocker still held through a
reset (a supply trip's brownout, say) would start the move again at boot, into the
same obstruction, for as long as it is held.

**Clearing a fault.** A stop command (rocker release, or stop from Home
Assistant) clears `FAULT` once it has been latched for at least 2 s. A stop
that arrives earlier is discarded. Letting go of the rocker promptly after a
fault therefore leaves it latched, and clearing takes a fresh press. The rule
is time-based only: holding the rocker more than 2 s past the fault and then
releasing it *does* clear the fault. The pending move request is dropped when
the fault fires, so the desk never resumes a move on its own after the clear.

Starting parameters: 20 kHz PWM, 500 ms ramp up, 300 ms ramp down, 50 ms
settle. Tune the ramps by feel.

### 7.3 To fill in

- `read_current_()` is implemented (both IDF 4.x `adc1_get_raw` and 5.x
  `adc_oneshot_read` paths, selected via `ESP_IDF_VERSION` - see
  `desk_cover.cpp`). The component now compiles without compiler warnings on ESPHome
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
  - Speed varies with load (§1.1), and a loaded raise draws 3–3.5 A, not
    steady (§2.4).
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

**Board prep, ahead of the sensor itself:** SDA/SCL break out to `TB3`
(GPIO38/GPIO21) and +3V3/GND to `TB6`, two more screw terminals of the same
type as TB1/TB2/TB4/TB5. GPIO21 sits on the same header side as GPIO38, so
TB3 wires straight to U1. GPIO37, the obvious neighbour, is out:
GPIO35-37 belong to the octal PSRAM on this N16R8 module.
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
- Wire colour to circuit number is predicted but unconfirmed (§1.6), and is
  **not required** for the build — noted only for completeness.
- Which of yellow / white is supply positive was never recorded. Also not
  required: circuits 3 and 4 are identified on the connector itself.
- The housings carry no legible moulded circuit numbers, but §1.6's numbering
  is now confirmed against Molex's own SD-5557-003 drawing, not just this
  file. Still worth marking the circuit 2 cavity with paint so the physical part
  carries the convention directly, rather than requiring a lookup.
- ERC (`kicad-cli sch erc`) reports documented gaps (unused MCU pins,
  U2/U3 spare units, SDA/SCL pending Phase 2) and artefacts of this
  design's power-flag/embedded-symbol conventions; `make check`'s own
  checkers and board parity are the gate.

---

## 10. Files

| File | Purpose |
|---|---|
| `APPENDIX.md` | Background, rejected alternatives, phase-2 analysis — not required to build |
| `CLAUDE.md` | Project context for Claude Code |
| `SHOPPING_LIST.md` | Purchase-ready BOM, grouped by supplier — see §6 for the narrative version |
| `schematics/desk.kicad_sch` / `.pdf` / `.svg` | **The chosen schematic design** |
| `schematics/desk.kicad_pcb` | **The chosen PCB layout** — 100×100mm, 2-layer, for a fab; laid out, not yet ordered (§6.5) |
| `schematics/NETLIST.md` | Connectivity reference, generated + annotated |
| `schematics/gen/` | Generator and its dependencies — see `CLAUDE.md` |
| `enclosure/shell.scad` / `.stl` | 3D-printable enclosure (solid floor, sliding top cover); sized for an earlier 70×100mm board, not yet re-parameterised (TODO.md); component clearance is an estimate, see the file's own header comment |
| `my_components/desk/` | ESPHome external component |
| `desk.yaml` | Example ESPHome config |

The schematic is KiCad 7 format (`version 20230121`); KiCad 7 and later open it. The board (`desk.kicad_pcb`) is KiCad 10 format and needs KiCad 10.
Symbols are embedded (either hand-drawn or copied from real KiCad libraries),
so there are no external library dependencies at open-time. Regenerate with
`cd schematics/gen && make` (or `python3 sch.py`, then
`kicad-cli sch export pdf ../desk.kicad_sch`).

---

## 11. Safety notes

- Mains lives in the PSU. All work here is on the 29 V side. Do not open the
  supply.
- 29 V will not hurt you, but a dead short across it will make a mess. The
  supply delivers well over 3.5 A (§2.4).
- The spindle is self-locking and holds the load unpowered. This is what makes
  coast an acceptable failure mode, and it is the single assumption most worth
  re-verifying if the frame is ever changed.
- The supply does not limit at 1.8 A (§2.4). The firmware's current cap
  is the collision protection, with the supply's own trip (above 4 A,
  unmeasured) behind it. A beefier PSU raises that backstop.
