#!/usr/bin/env python3
"""desk - Jysk Slangerup desk retrofit, in-line drive.

No transfer relay and no in-place fallback. The box sits in the 4-core
cable and permanently owns the winding; the handset is permanently fed
3V3 and its rockers are plain inputs.

Reverting is physical: motor - box - handset  becomes  motor - handset.
"""
import sys  # noqa: E402

from symbols import (Schematic, GNDS, RAILS, _rail, R_, C_, CP_, DH,  # noqa: E402
                     TVS, NMOS, NMOS_SGD, L_, MOT, LIM, RLY, BUCK, MCU, GPIO_PIN,
                     MCU_5V, MCU_GND, MCU_3V3, MONO, AND2,
                     BJT_NPN, BJT_PNP, ACS, CONN, PSU, AC_FLAG, ROCKER, TERM2,
                     JP4, HDR9)

s = Schematic("desk", "Slangerup desk retrofit - in-line drive",
              "Box owns the winding; unplug it to revert", paper="A1")

_n = [0]


def _uref():
    _n[0] += 1
    return f"#PWR{_n[0]:03d}"


def gnd_tap(x, y):
    # Nudge is a full grid step (1.27), not 1mm - snap() rounds both
    # endpoints to the nearest grid point, and a 1mm nudge sometimes
    # rounds to the SAME point as its own start (whenever y falls in the
    # part of its grid cell where +1mm doesn't cross the rounding
    # boundary), producing an invisible zero-length wire. Adding exactly
    # one grid step always lands one step over, never the same point.
    s.place(GNDS, _uref(), "GND", x, y + 1.27, hide_ref=True, hide_val=True)
    s.wire((x, y), (x, y + 1.27))


def tap(x, y, name):
    if name not in RAILS:
        RAILS[name] = _rail(name)
    s.place(RAILS[name], _uref(), name, x, y - 1.27, hide_ref=True)
    s.wire((x, y), (x, y - 1.27))


def pigtail_pair(jt, jb, tt, tb):
    # Pigtail plug pins (jt over jb, one column) to a screw terminal's two
    # pins (tt over tb) on the same row, crossing nothing: the upper pair
    # loops over the plug's own label and the terminal's name and drops
    # onto tt from above, the lower pair drops
    # from the plug and comes up into tb from below. Needs the terminal's
    # pin column outside the plug's label and the plug column outside the
    # terminal body - the placements below keep both true.
    top_y = jt[1] - 6.35  # above the terminal's name
    s.wire(jt, (jt[0], top_y), (tt[0], top_y), tt)
    bot_y = tb[1] + 5.08  # clear of the terminal's value text
    s.wire(jb, (jb[0], bot_y), (tb[0], bot_y), tb)
    for p in (jt, jb, tt, tb):
        s.junction(p)


def pigtail_break(pin, net_name, note, dx1, dy, dx2):
    # J2/J3 (the board-side Mini-Fits) aren't drawn (see symbols.py) - the
    # pigtail that used to mate with them is real, off-board wire, so
    # TB1-4 and J1/J4 need an actual net link across that gap, not just
    # the prose that used to be the only connection (see conversation).
    # A matching glabel is the standard KiCad way to say "this net
    # continues somewhere else on the page" - dx1 first (perpendicular
    # to whatever axis the pin's own existing wire already uses, so this
    # new branch can never be mistaken for a continuation of it), then
    # dy to clear the local clutter, then dx2 into the label itself so
    # every label in this file keeps the same horizontal-approach shape
    # (angle 0/180 - see RIGHT_SIDE/LEFT_SIDE above).
    #
    # Two pins of the same 2-pin part share one x column (only their y
    # differs, by the part's own pitch). Calling this on both with the
    # same dx1 puts both rises on that exact column - dy (8+) dwarfs a
    # 2.54 pitch, so the two rises don't just run parallel nearby, they
    # overlap on the SAME line: a dead short between two different
    # nets, not a visual nicety fixed by matching dy. dx1 must differ
    # between the two calls (0 and something else entirely) so the two
    # rises are never on the same column in the first place.
    x0, y0 = pin
    x1 = x0 + dx1
    y1 = y0 - dy
    x2 = x1 + dx2
    s.wire((x0, y0), (x1, y0), (x1, y1), (x2, y1))
    ang = 0 if dx2 >= 0 else 180
    s.glabel(net_name, x2, y1, angle=ang)
    if note:
        nx = x2 + 1 if dx2 >= 0 else x2 - 1 - 0.9 * len(note)
        s.note(note, nx, y1 - 2.5, 1.0)


V5, VS, V3 = "+5V", "VSW", "+3V3"


def place_with_note(sym, ref, value, x, y, note, val_at, **kw):
    # A symbol field is single-line in KiCad's editor (an embedded newline
    # shows as "?" there, though kicad-cli renders it), so the second line
    # of a long value is a centred text note right under the field.
    vx, vy = (round(round(v / 1.27) * 1.27, 2) for v in val_at)
    s.place(sym, ref, value, x, y, val_at=(vx, vy), **kw)
    s.note(note, vx, vy + 1.9, 1.0, centred=True)


def hres_text(x, y, below=False, gap=0.0):
    # Ref over value, centred on a horizontal two-pin part at x,y, on the
    # side away from its neighbour: the symbol's side-mounted default
    # rotates to ref and value on one row. Grid multiples only - place()
    # snaps text to 1.27.
    if below:
        return dict(ref_at=(x, y + 2.54 + gap), val_at=(x, y + 5.08 + gap),
                    justify="")
    return dict(ref_at=(x, y - 5.08 - gap), val_at=(x, y - 2.54 - gap),
                justify="")


def ic_text(x, y, left, top):
    # Every IC's ref over value, left-aligned at its body's top-left corner
    # (left/top: body edges relative to the symbol origin), as U1 has.
    # Value 2.54 above the body, ref 2.54 above that - U4's spacing.
    return dict(ref_at=(x + left, y - top - 5.08),
                val_at=(x + left, y - top - 2.54), justify="left")


def pwr_text(x, y, top=7.62):
    # A power-only unit (VCC pin out of the top middle): ref over value,
    # left-aligned just right of the VCC pin, above the body - as U4.
    return dict(ref_at=(x + 2.54, y - top - 5.08),
                val_at=(x + 2.54, y - top - 2.54), justify="left")


def vtext(x, y, dx=3.81):
    # Ref over value beside a vertical (rotated) two-pin part; negative dx
    # puts it on the left, right-aligned against the part.
    return dict(ref_at=(x + dx, y - 1.27), val_at=(x + dx, y + 1.27),
                justify="left" if dx > 0 else "right")

# ========================================================== controller ====
# Shifted 230mm left of where this whole CONTROLLER-through-DRIVE block
# used to sit, to make room for SUPPLY to move to the right instead (next
# to J2, which it now wires to directly - see SUPPLY section and
# conversation).
s.note("CONTROLLER", 55, 80, 2.8)
# Off-board: U2's own 2x22 header is a genuine copper-layer capacity
# wall on this PCB (see JP2/JP3/JP4 in symbols.py) - it lives elsewhere
# as a free-standing DevKitC, wired in over JST-XH pigtails instead of
# a footprint here.
s.place(MCU, "U1", "ESP32", 90, 150)
# U2 has no footprint on this board at all any more (see the on_board
# note above), so NONE of its pins connect by drawn PCB-shaped wiring -
# every one of them reaches the rest of the circuit either as a plain
# power-rail tap (5V/3V3/GND - already global nets, nothing pigtail-
# specific needed) or via a matching schematic label picked up by one
# of three small JST-XH connectors below, grouped by function: power,
# the four drive outputs, and the rocker/current-sense inputs. Which
# physical DevKitC pin carries which signal still matters for firmware
# (SIGNAL_GPIO below) and for wiring the real pigtail harness later,
# but no longer for PCB routing - there's no PCB copper here to route.
mcu_5v, mcu_gnd, mcu_3v3 = (s.pin("U1", MCU_5V), s.pin("U1", MCU_GND),
                            s.pin("U1", MCU_3V3))
s.wire(mcu_5v, (mcu_5v[0], mcu_5v[1] - 10))
tap(mcu_5v[0], mcu_5v[1] - 10, V5)
s.wire(mcu_gnd, (mcu_gnd[0], mcu_gnd[1] + 10))
gnd_tap(mcu_gnd[0], mcu_gnd[1] + 10)
s.wire(mcu_3v3, (mcu_3v3[0], mcu_3v3[1] - 14))
tap(mcu_3v3[0], mcu_3v3[1] - 14, V3)

# Constraints on the GPIO choice (firmware-side, unaffected by U2 no
# longer being on this PCB): avoid strapping (0/3/45/46), avoid this
# module's flash/PSRAM-reserved range (22-37 - wider than usual since
# this is an N16R8/octal-PSRAM part), avoid native USB (19/20), keep
# ISENSE on an ADC1-capable pin.
SIGNAL_GPIO = {"KICK": 4, "ISENSE": 2, "SW_A": 9, "SW_B": 10,
               "SDA": 38, "SCL": 21, "DIR_A": 5, "DIR_B": 41, "PWM": 42}
# DIR_A moved GPIO39 -> GPIO5 (revision 2): GPIO39 is MTCK, whose ~45k
# internal pull-up is on from reset until firmware sets the pin up
# (ESP32-S3 datasheet Table 2-1, note 7). Against R8's 10k that held
# DIR_A at ~0.6V, close to the HCT08's 0.8V VIL max, so R8 alone no
# longer guaranteed the boot state. GPIO5 has no reset pull and only
# glitches low at power-up, harmless on an active-high line.
# DIR_B moved GPIO40 -> GPIO41 (revision 2): in USB-OTG download boot
# the ROM drives MTDO (GPIO40) high, which R9 cannot hold low, so K2
# could pull in during boot. MTDI (GPIO41) stays an input there.
# SDA/SCL are GPIO38/GPIO21: on the same side of U1, so TB3 wires
# straight to it, and neither is strapping, PSRAM-reserved or native USB.
PIN = {sig: GPIO_PIN[g] for sig, g in SIGNAL_GPIO.items()}

OUT = {PIN["DIR_A"]: "DIR_A", PIN["DIR_B"]: "DIR_B", PIN["PWM"]: "PWM",
       PIN["KICK"]: "KICK", PIN["ISENSE"]: "ISENSE",
       PIN["SDA"]: "SDA", PIN["SCL"]: "SCL", PIN["SW_A"]: "SW_A",
       PIN["SW_B"]: "SW_B"}
pins = {k: s.pin("U1", k) for k in OUT}

# Every direct breakout off U2's own body gets the SAME stub length and
# a glabel with its signal's name - that's the whole connection on this
# end. JPDRV below (and its destination-side counterpart near
# WATCHDOG+GATING), plus the rocker/current-sense circuitry in HANDSET
# INTERFACE, pick these up purely by matching label, the same mechanism
# WDOG already uses. Length
# is purely cosmetic (there's no PCB copper to route here, so it's never
# routing-constrained the way a real stub would be) - one shared length
# keeps every label lined up in a single column per side instead of the
# ragged mix that piled up as signals were added one at a time.
#
# KICK/DIR_A/ISENSE/SW_A/SW_B/SDA/SCL exit U2's RIGHT side, DIR_B/PWM
# its LEFT side (the real symbol's own pin layout, checked directly
# against MCU.pins_by_unit - do not swap without rechecking). Routing a
# "left" pin's stub off to the right - as an earlier version of this did
# - drags the wire back across the entire 44-pin body, where it can run
# straight through another pin's own connection point and short onto
# whatever THAT pin carries (that's what happened to DIR_A/+5V and
# SW_B/+3V3 here: a short ERC didn't have geometry to flag as
# "overlapping", since it's a wire passing through a pin tip, not two
# collinear segments). Each stub must exit on its pin's own side, and
# each label's anchor tip must face back along the wire it terminates -
# glabel's angle=180 puts the tip on the right and grows the text left
# (the mirror of its left-side default), matching a stub that arrives
# from the right. Without it the wire runs into the label's flat back
# edge instead of its point.
STUB_LEN = 20.32
# ISENSE isn't in this list - see the current-sense divider below, which
# wires straight to U2's own pin instead of a uniform stub+label.
# SDA/SCL aren't in either list: TB3 is wired straight to their pins
# (see the ToF section).
RIGHT_SIDE = (PIN["KICK"], PIN["DIR_A"], PIN["SW_A"], PIN["SW_B"])
LEFT_SIDE = (PIN["DIR_B"], PIN["PWM"])
SERIES = ("KICK", "DIR_A", "DIR_B", "PWM")  # 1k each, see below

# KICK and the drive lines get their 1k inline on the stub: GPIO side
# named "<name>_IO" by a local label next to the pin, U2/U3 side by the
# glabel. With USB alone the devkit's GPIOs still drive while this
# board's +5V is dead: straight into U2/U3 that pushes current through
# their input clamp diodes (74HCT123/08: +/-20 mA abs max) and half-powers
# +5V. 1k limits it to ~3 mA; HCT inputs draw nothing, so the levels don't
# move (DIR/PWM: 3.0V across the 10k pull-downs, above VIH 2.0V).
# KICK/DIR_A and DIR_B/PWM sit on adjacent pins, so each pair's text goes
# on its outer side, ref and value on one row.
SERIES_REF = {"KICK": "R14", "DIR_A": "R15", "DIR_B": "R16", "PWM": "R17"}
OUTER_UP = {PIN["KICK"]: True, PIN["DIR_A"]: False,
            PIN["DIR_B"]: True, PIN["PWM"]: False}


def stub(num, side):
    p = pins[num]
    x = p[0] + side * STUB_LEN
    angle = 0 if side > 0 else 180
    name = OUT[num]
    if name not in SERIES:
        s.wire(p, (x, p[1]))
        s.glabel(name, x, p[1], angle=angle)
        return
    ref = SERIES_REF[name]
    rx = p[0] + side * 15.24
    ty = p[1] + (-2.54 if OUTER_UP[num] else 2.54)
    # Pin 1 on the GPIO side on both sides of U1, as on the board.
    s.place(R_, ref, "1k", rx, p[1], angle=90 if side > 0 else 270,
            ref_at=(rx - 2.54, ty), val_at=(rx + 2.54, ty), justify="")
    near, far = sorted((s.pin(ref, "1"), s.pin(ref, "2")),
                       key=lambda q: abs(q[0] - p[0]))
    s.wire(p, near)
    s.label(name + "_IO", p[0] + side * 1.27 if side > 0 else near[0] + 1.27,
            p[1])
    s.wire(far, (x, p[1]))
    s.glabel(name, x, p[1], angle=angle)


for num in RIGHT_SIDE:
    stub(num, 1)
for num in LEFT_SIDE:
    stub(num, -1)


# Current-sense divider (R1/R2), next to U1's ISENSE pin (GPIO2) and
# wired to it directly. U4 (the ACS712) stays in SUPPLY/DRIVE, next to the
# current it measures; only VIOUT, its raw output, crosses the sheet, as a
# label.
isense_pin = pins[PIN["ISENSE"]]
RX = isense_pin[0] + 35
# SB560, lying flat like every other two-lead part (README §6.5).
SB560_FP = "Diode_THT:D_DO-201AD_P12.70mm_Horizontal"
s.place(R_, "R1", "10k", RX, isense_pin[1] - 6.35)
s.place(R_, "R2", "20k", RX, isense_pin[1] + 6.35)
r4_top, r4_bot = s.pin("R1", "1"), s.pin("R1", "2")
r5_top, r5_bot = s.pin("R2", "1"), s.pin("R2", "2")
s.wire(r4_bot, r5_top)
# R1/R2 are centred on ISENSE's own row (isense_pin[1] == the midpoint
# of r4_bot/r5_top below), so the tap wire back to U1 is a single
# straight line, no jog needed.
tap_y = (r4_bot[1] + r5_top[1]) / 2
s.wire(isense_pin, (RX, tap_y))
s.junction((RX, tap_y))
# Named, so the net is ISENSE everywhere (NETLIST.md, CLAUDE.md invariant 5).
s.label("ISENSE", isense_pin[0] + 10.16, tap_y)
# C8 holds the ADC's sample-and-hold kick off the 6.7k divider and,
# with C3 (47n on U4's FILTER, ~2kHz), keeps PWM ripple out of the
# single-sample end-stop decisions.
# Beside R2, not on the tap wire: below that wire is KICK's label row.
C8X = RX + 10.16
s.place(C_, "C8", "100n", C8X, r5_top[1] + 3.81)
s.wire(r5_top, s.pin("C8", "1"))
s.junction(r5_top)
c8_bot = s.pin("C8", "2")
s.wire(c8_bot, (C8X, c8_bot[1] + 5.08))
gnd_tap(C8X, c8_bot[1] + 5.08)
s.wire(r4_top, (r4_top[0] + 2.54, r4_top[1]))
s.glabel("VIOUT", r4_top[0] + 2.54, r4_top[1])
gnd_y = r5_bot[1] + 5
s.wire(r5_bot, (RX, gnd_y))
gnd_tap(RX, gnd_y)


# U2 PIGTAILS block removed (long-shot experiment: U2 is back on this
# board directly - see its own placement above). JP1/JP2/JP3 used to be
# U2's off-board stand-in; now U2 IS the board-side part, so they'd just
# be duplicate symbols carrying labels U2 already carries on its own
# pins. JP4 and JP6 (the sense/power pigtails that used to mate with
# those, back when U2 was a separate off-board DevKitC) are dropped for
# the same reason: U2 is on this board directly now, so there's no cable
# run between it and the rest of this sheet any more - SW_A/SW_B/
# ISENSE and +5V/+3V3/GND already reach wherever they're needed as
# matching global labels off U2's own pins above, the same mechanism
# WDOG/KICK use.

# HANDSET INTERFACE: rocker dividers + J3 (to handset). Placed above
# the "HANDSET (unmodified)" reference block below it, not just any
# free gap - this is the section that actually feeds that connector,
# so the two read as one visual unit.
s.note("HANDSET INTERFACE", 520, 300, 2.8)
# SW_A/SW_B/ISENSE arrive here as matching global labels off U2's own
# pins (see CONTROLLER above) - no physical pigtail connector in between
# any more now that U2 is on this board directly (JP4, the "sense
# pigtail" that used to sit here, is gone - see the note above). The
# column/rows below match where JP4's own pins used to land, purely so
# R11/R13/R14/R15/TB3/TB4 below don't have to move.
NODEX = {PIN["SW_A"]: 540.0, PIN["SW_B"]: 550.0}
SENSE_X0 = 524.51
SENSE_Y = {PIN["SW_A"]: 339.09, PIN["SW_B"]: 341.63}
jpsns2_pins = {}
for num in (PIN["SW_A"], PIN["SW_B"]):
    y = SENSE_Y[num]
    p = (SENSE_X0, y)
    # Wire from here to NODEX is drawn below, in the R11/R14 loop - not
    # here too, which would just double-draw the same segment.
    s.glabel(OUT[num], SENSE_X0, y, angle=180)
    jpsns2_pins[num] = p
# ISENSE has no business in this section at all - it was only ever here
# because it shared JP4's physical connector with SW_A/SW_B, not
# because it's logically part of the handset interface. It connects
# straight to U2 now (see CONTROLLER), so there's nothing to draw here.
# J3 (the board-side Mini-Fit to the handset) is dropped from this sheet
# - see symbols.py. Two 2-position screw terminals (handset signal pair,
# handset power pair) take its place, at the exact spot its two pin
# columns used to occupy, so the rest of this section doesn't need to
# change. TB3 pins point left toward the resistor dividers next to U2 -
# HND_A/HND_B go there. TB4 pins point right, so +3V3/GND tap off to its
# right instead (no README circuit-number constraint here like TB1/TB2
# have, so sides are assigned for routing, not to match an external
# reference). Same row as SW_A/R11 (pin 1 shares the 2.54mm pitch too),
# so no vertical nudge is needed to land it exactly.
s.place(TERM2, "TB1", "signal pair", 584.14, jpsns2_pins[PIN["SW_A"]][1])
# mirror="y": TB4's wire goes right (to +3V3/GND), not left - unmirrored,
# its pins (and so its body) would sit on the wrong side, putting that
# wire through TB4 itself instead of clear of it. Moved right of where
# J3's own pin 3/4 column used to be, same reasoning as TB2.
s.place(TERM2, "TB2", "power pair", 629.92, jpsns2_pins[PIN["SW_A"]][1],
        mirror="y")
PULLX = {}  # pull-up columns, between R3/R4 and TB1
for num, rs, tref, jn in ((PIN["SW_A"], "R3", "TB1", "1"),
                          (PIN["SW_B"], "R4", "TB1", "2")):
    p = jpsns2_pins[num]
    nx = NODEX[num]
    s.wire(p, (nx, p[1]))
    # R4's row is below R3's, so its text goes under it, not across
    # R3's wire.
    # Both in R3's column, a straight wire on to TB1.
    r34_x = NODEX[PIN["SW_A"]] + 20
    # 1k series, in front of the GPIO only: the pull-up sits on the
    # handset side (below), so the rocker's contact resistance divides
    # against 5k6 alone.
    s.place(R_, rs, "1k", r34_x, p[1], angle=90,
            **hres_text(r34_x, p[1], below=(rs == "R4")))
    s.wire((nx, p[1]), s.pin(rs, "1"))
    # R14's own pin2 lands exactly on TB3's pin here (25mm centres was
    # tuned for R11's own gap, not this one) - wire() itself drops a
    # zero-length segment like this rather than drawing an invisible
    # stub between two already-coincident points. R11's own pin2 does
    # NOT land on TB3's row - jog vertically at R11's own column first
    # (not TB3's: that column is already R14's own wire down to TB3
    # pin 2, and landing a second wire on it would overlap that run)
    # rather than drawing a straight diagonal between the two.
    r2, tb = s.pin(rs, "2"), s.pin(tref, jn)
    if r2[0] == tb[0] or r2[1] == tb[1]:
        s.wire(r2, tb)
    else:
        s.wire(r2, (r2[0], tb[1]), tb)
    PULLX[num] = r2[0] + (3.81 if rs == "R3" else 8.89)

# R13/R15 share R13's row (SW_A's) instead of each sitting on its own
# signal's row - SW_A/SW_B are only 2.54mm apart, so R15 at SW_B's
# own height would put its body right in SW_A's horizontal wire above.
# R15 drops its own short stub down to SW_B's row instead. Shifted up
# an extra 8mm from a plain -3.81 (just clearing the row below) so the
# +3V3 tap wire above isn't stretched so much longer than the drop to
# the row below - was a 16.83mm run up vs. under 8mm down.
pullup_y = jpsns2_pins[PIN["SW_A"]][1] - 3.81 - 8
# Pull-ups on the handset side of R3/R4: 5k6 passes ~0.6 mA through a
# pressed rocker (the OEM power contacts, worn by years of 29 V / 1.8 A,
# could read intermittently at ~0.1 mA) and reads low up to ~1.8 kOhm of
# contact plus wiring resistance. On the GPIO side, R3/R4 added to the
# contact's share and the limit was ~570 Ohm.
for num, rp in ((PIN["SW_A"], "R5"), (PIN["SW_B"], "R6")):
    nx = PULLX[num]
    # R5's text goes left, R6's right: side by side, they'd collide.
    side = -1 if rp == "R5" else 1
    s.place(R_, rp, "5k6", nx, pullup_y,
            ref_at=(nx + side * 2.54, pullup_y - 1.27),
            val_at=(nx + side * 2.54, pullup_y + 1.27),
            justify="right" if side < 0 else "left")
    # rtop (pin 1) sits ABOVE pin 2 (smaller y) - the +3V3 tap must go
    # further up (smaller y still), not down past y=80: a wire from pin
    # 1 down through pin 2's own coordinate would short the resistor out
    # (pin 2 sitting exactly on that wire's path) and tie +3V3 straight
    # onto the SW_A/SW_B node - which is exactly the short ERC found.
    rtop = s.pin(rp, "1")
    s.wire(rtop, (rtop[0], 315))
    tap(nx, 315, V3)
    rbot = s.pin(rp, "2")
    junc_y = jpsns2_pins[num][1]
    if rbot[1] != junc_y:
        s.wire(rbot, (rbot[0], junc_y))
    s.junction((nx, junc_y))

# W2: the handset pigtail - same reasoning as W1's own J2 (see SUPPLY):
# a real Mini-Fit Jr plug (J3), crimped onto the pigtail, is a distinct
# part from J4's fixed receptacle in the handset, and belongs on the
# page. TB3 (signal pair) feeds pins 1/2 from the left, matching their
# own exit side; TB4 (power pair) feeds pins 3/4 from the right, same
# as TB2/J2.
# J1 sits between TB1 and TB2 on their own row; each terminal is far
# enough out that its pin column clears J1's labels (see pigtail_pair).
J3X, J3Y = 606.5, jpsns2_pins[PIN["SW_A"]][1]
place_with_note(CONN, "J1", "on pigtail", J3X, J3Y,
                "plug crimped here, mates with J4", (J3X, J3Y - 12.7),
                on_board=False)
j3p_a, j3p_b = s.pin("J1", "1"), s.pin("J1", "2")
j3p_3v3, j3p_gnd = s.pin("J1", "3"), s.pin("J1", "4")

hnd_a, hnd_b = s.pin("TB1", "1"), s.pin("TB1", "2")
# Jog to J3's own column first, THEN rise - arriving vertically, not
# horizontally, so the outgoing label below (also leaving left) can't
# retrace this same span (it did, the first time this was written).
# J3's pins 1/2 (and 3/4) share one x column, 2.54mm apart - see J2's
# own note above (SUPPLY) for why each pin gets its own distinct jog
# column instead of one going straight in.
pigtail_pair(j3p_a, j3p_b, hnd_a, hnd_b)

j3_3v3, j3_gnd = s.pin("TB2", "1"), s.pin("TB2", "2")
s.wire(j3_3v3, (j3_3v3[0] + 6, j3_3v3[1]))
tap(j3_3v3[0] + 6, j3_3v3[1], V3)
s.wire(j3_gnd, (j3_gnd[0] + 6, j3_gnd[1]))
gnd_tap(j3_gnd[0] + 6, j3_gnd[1])
pigtail_pair(j3p_3v3, j3p_gnd, j3_3v3, j3_gnd)

s.wire(j3p_a, (j3p_a[0] - 2.54, j3p_a[1]))
s.glabel("HND_A", j3p_a[0] - 2.54, j3p_a[1], angle=180)
s.wire(j3p_b, (j3p_b[0] - 2.54, j3p_b[1]))
s.glabel("HND_B", j3p_b[0] - 2.54, j3p_b[1], angle=180)
s.wire(j3p_3v3, (j3p_3v3[0] + 2.54, j3p_3v3[1]))
s.glabel("+3V3", j3p_3v3[0] + 2.54, j3p_3v3[1])
# Left, not right - gnd's own incoming wire above jogs in from the
# right (its escape column), so a rightward label here would retrace
# part of that same span rather than continuing past it.
# Right, not left - gnd's own jog above arrives moving rightward (same
# direction as 3v3's), so a leftward label here would retrace it.
s.wire(j3p_gnd, (j3p_gnd[0] + 2.54, j3p_gnd[1]))
s.glabel("GND", j3p_gnd[0] + 2.54, j3p_gnd[1])
s.note("W2: pigtail, 4-cond, bare wire into TB1/TB2", j3p_a[0] - 6, J3Y - 17, 1.0)
# Centered under TB3/TB4 (note() anchors text at its left edge, so
# offset by half the estimated string width), a bit below their own
# row - clear of TB3/TB4's bodies but still inside the HANDSET
# INTERFACE section above the "HANDSET (unmodified)" box below it.
NOTE_TEXT = "handset sees 3V3 only - 29V never reaches it"
j3_cx = (s.pin("TB1", "1")[0] + s.pin("TB2", "1")[0]) / 2
note_y = jpsns2_pins[PIN["SW_A"]][1] + 20
s.note(NOTE_TEXT, j3_cx - len(NOTE_TEXT) * 1.7 * 0.6 / 2, note_y, 1.7)

# ============================================ tof sensor prep (phase 2) ==
# Not a real connection yet - Phase 2 (README 8) isn't started. This just
# breaks SDA/SCL out to a screw terminal now, while the board is being
# built anyway, so adding the VL53L1X later doesn't need a re-spin.
# TB6 carries the sensor's +3V3/GND (board revision 2; before that the
# plan was a second wire under each of TB2's screws, which assumed those
# clamps take two wires). Same TERM2 part as TB1/TB2/TB4/TB5. Sits just right of
# U1's lower pins, below SDA's own stub, so the pair reads as part of the
# controller rather than of the handset interface.
# SDA (GPIO38) runs straight into TB3 pin 2; SCL (GPIO21, four pins
# higher) drops to pin 1 one row above. TB3's order is free.
p_sda, p_scl = pins[PIN["SDA"]], pins[PIN["SCL"]]
s.place(TERM2, "TB3", "ToF signal pair", p_sda[0] + 25.4, p_sda[1] - 2.54)
tof_scl, tof_sda = s.pin("TB3", "1"), s.pin("TB3", "2")
s.wire(p_sda, tof_sda)
s.label("SDA", p_sda[0] + 5.08, p_sda[1])
scl_x = tof_scl[0] - 7.62
s.wire(p_scl, (scl_x, p_scl[1]), (scl_x, tof_scl[1]), tof_scl)
s.label("SCL", p_scl[0] + 5.08, p_scl[1])
s.place(TERM2, "TB6", "ToF power pair", p_sda[0] + 25.4, p_sda[1] + 12.7)
tof_v, tof_g = s.pin("TB6", "1"), s.pin("TB6", "2")
tof_px = tof_v[0] - 5.08
s.wire(tof_v, (tof_px, tof_v[1]), (tof_px, tof_v[1] - 3.81))
tap(tof_px, tof_v[1] - 3.81, V3)
s.wire(tof_g, (tof_px, tof_g[1]), (tof_px, tof_g[1] + 3.81))
gnd_tap(tof_px, tof_g[1] + 3.81)

# ===================================================== watchdog + gating ==
s.note("WATCHDOG + GATING", 250, 80, 2.8)
# U2 is a 74HCT123, drawn with the library's 74LS123 symbol (see
# symbols.py) - unit 1 (A/B/Clr/Cext/
# RCext/Q, the half this design actually uses) kept at KICK's height
# purely for layout tidiness now (KICK arrives via a hand-soldered
# pigtail into JP2, not a drawn wire, so this is no longer load-bearing
# for a straight line - just a reasonable row to put U3 on). Unit 3
# (shared VCC/GND) is a separate placement above it, Kicad's convention
# for multi-unit parts.
U3X = 300.0
_, a_py = MONO.offset("1", unit=1)
u3_y = pins[PIN["KICK"]][1] + a_py
s.place(MONO, "U2", "74HCT123", U3X, u3_y, unit=1,
        **ic_text(U3X, u3_y, -7.62, 7.62))
# Unit 3 (shared VCC/GND) sits beside unit 1 now, same row, instead of
# above it - default ref/value placement (beside, not above) already
# suits a power-only unit with no body room above.
U2C_X = U3X + 66.04  # power unit after the spare half, C6 beside it
s.place(MONO, "U2", "74HCT123", U2C_X, u3_y, unit=3,
        **pwr_text(U2C_X, u3_y))

# KICK drives B (rising-edge trigger) with A tied low. The other way
# round (KICK on A, B and Clr high) idles at A=L, B=H, where Clr rising
# with +5V at power-up is itself a trigger, and so is KICK falling
# through R12 when the ESP32 resets mid-kick (74HCT123 truth table):
# WDOG high with no kick. Idling at A=L, B=L, neither fires (Clr rising
# while KICK is high still does: README 4.5).
pa = s.pin("U2", "1", unit=1)
pb = s.pin("U2", "2", unit=1)
pclr = s.pin("U2", "3", unit=1)
BX = 280.67
s.wire(pclr, (BX, pclr[1]), (BX, 108.95))
tap(BX, 108.95, V5)

pvcc = s.pin("U2", "16", unit=3)
s.wire(pvcc, (pvcc[0], 108.95))
tap(pvcc[0], 108.95, V5)
pgnd = s.pin("U2", "8", unit=3)
s.wire(pgnd, (pgnd[0], pgnd[1] + 3.81))
gnd_tap(pgnd[0], pgnd[1] + 3.81)


def decouple(ref, vcc, gnd, dx, gy):
    # 100n VCC-GND bypass, wired straight across the chip's own power
    # unit (tee into its VCC and GND stubs) so the pairing is explicit;
    # on the PCB it belongs right at the VCC pin. The relay coils and the
    # buck share this +5V rail.
    x = vcc[0] + dx
    s.place(C_, ref, "100n", x, (vcc[1] + gnd[1]) / 2)
    top, bot = s.pin(ref, "1"), s.pin(ref, "2")
    vy = vcc[1] - 2.54
    s.wire(top, (x, vy), (vcc[0], vy))
    s.junction((vcc[0], vy))
    s.wire(bot, (x, gy), (gnd[0], gy))
    s.junction((gnd[0], gy))


decouple("C6", pvcc, pgnd, 15.24, pgnd[1] + 3.81)  # clear of U2C's text

# Cext/RCext tied together (per the 74HC123 R/C timing configuration),
# feeding in from a shared row to their left instead of reaching back
# across the body. R3 hangs down from its own +5V flag onto that row;
# C3 (now horizontal - rotated 90, was vertical) sits directly on it.
# The timing cap goes BETWEEN Cext (14) and RCext (15), with Cext at
# ground - not both pins on one node, which is how the first fab board
# was drawn and which shorts the cap out (README 5). The R/C row feeds
# RCext only; Cext gets its own ground right at the pin, and C1's far
# leg is already on GND, so C1 ends up across 14/15 as the datasheet
# wants.
p14, p15 = s.pin("U2", "14", unit=1), s.pin("U2", "15", unit=1)
ROW_Y = p15[1]  # R7/C1 row level with RCext, a straight run in
# A (pin 1, just below Cext) shares Cext's ground - see the trigger note.
a_x = p14[0] - 1.27
s.wire(p14, (a_x, p14[1]))
s.wire((a_x, p14[1]), (p14[0] - 3.81, p14[1]))
gnd_tap(p14[0] - 3.81, p14[1])
s.wire(pa, (a_x, pa[1]), (a_x, p14[1]))
s.junction((a_x, p14[1]))

# Unused second monostable: inputs tied low (Clr low holds it reset), not
# left floating - a floating CMOS input can sit mid-rail and draw
# shoot-through current. Its Cext/RCext and outputs stay open.
U2B_X = U3X + 40.64  # its input bus clears U2A's Q column
s.place(MONO, "U2", "74HCT123", U2B_X, u3_y, unit=2,
        **ic_text(U2B_X, u3_y, -7.62, 7.62))
u2b_a, u2b_b = s.pin("U2", "9", unit=2), s.pin("U2", "10", unit=2)
# Its Cext (pin 6) grounded too, as some vendors' datasheets require.
u2b_cx = s.pin("U2", "6", unit=2)
s.wire(u2b_cx, (u2b_cx[0] - 3.81, u2b_cx[1]))
gnd_tap(u2b_cx[0] - 3.81, u2b_cx[1])
u2b_clr = s.pin("U2", "11", unit=2)
u2b_bus = u2b_a[0] - 5.08
u2b_gy = u2b_clr[1] + 2.54
s.wire(u2b_a, (u2b_bus, u2b_a[1]), (u2b_bus, u2b_gy), (u2b_clr[0], u2b_gy))
s.wire(u2b_b, (u2b_bus, u2b_b[1]))
s.junction((u2b_bus, u2b_b[1]))
s.wire(u2b_clr, (u2b_clr[0], u2b_gy))
s.junction((u2b_clr[0], u2b_gy))
gnd_tap(u2b_clr[0], u2b_gy)

R3X = 265.43
s.place(R_, "R7", "100k", R3X, ROW_Y - 3.81)
r3_hi, r3_lo = s.pin("R7", "1"), s.pin("R7", "2")
s.wire(r3_hi, (r3_hi[0], 108.95))
tap(r3_hi[0], 108.95, V5)
s.wire(r3_lo, (p14[0], ROW_Y))

C3X = R3X - 3.81 - 5.08  # 2u from C1's pin to R7's column
s.place(C_, "C1", "2u2", C3X, ROW_Y, angle=90, **hres_text(C3X, ROW_Y, gap=1.27))  # taller plates
c3_l, c3_r = s.pin("C1", "1"), s.pin("C1", "2")
s.wire(c3_r, r3_lo)

# D10: if +5V collapses fast (D9 failing short), C1 would discharge into
# RCext through U2's input structure; NXP's datasheet asks for a diode
# from RCext to VCC for that.
D10X = R3X + 7.62  # clear of R7's ref and value
s.place(DH, "D10", "BAT85", D10X, ROW_Y - 3.81, angle=270,
        **vtext(D10X, ROW_Y - 3.81, dx=2.54))
d10_k, d10_a = s.pin("D10", "1"), s.pin("D10", "2")
assert d10_k[1] < d10_a[1], "D10 must point up, cathode to +5V"
s.wire(d10_a, (d10_a[0], ROW_Y))
s.junction((d10_a[0], ROW_Y))
s.wire(d10_k, (d10_k[0], 108.95))
tap(d10_k[0], 108.95, V5)

GNDX = c3_l[0] - 3.81  # 2u GND stub
s.wire(c3_l, (GNDX, ROW_Y))
gnd_tap(GNDX, ROW_Y)

# Real part: all three gates are units of ONE 74LS08 package (ref "U3"),
# not three separate ICs the way the old hand-drawn symbol modelled them
# - "three gates of one 74HC08" was already true before, this just makes
# the schematic say so instead of the note off to the side saying it.
# Pin numbers per unit (top input, bottom input, output) aren't in unit
# order (unit 3 draws pins 9/10/8, not 7/8/9) since they're the real
# package's own numbering, not something chosen for this layout.
GATE_PINS = {1: ("1", "2", "3"), 2: ("4", "5", "6"), 3: ("9", "10", "8")}
# Which SIGNAL drives which unit is NOT arbitrary, despite the gates
# being electrically identical: unit 1's output is hardwired below to
# Q2 (-> K1 = up, so it must carry DIR_A), unit 2's to Q3 (-> K2 = down,
# DIR_B), and unit 3's to the Q4/Q5 push-pull -> Q1 (the PWM FET, so it
# must carry PWM) - see the Q2/Q3 loop and `pu6 = ...unit=3` below. (An
# earlier version of this reassignment tried swapping which row units 2
# and 3 are drawn on instead of picking different MCU pins - don't: Q3's
# and Q4/Q5's own placement are each derived from their driving unit's
# row, so that swap dragged those parts 37mm into each other and
# reintroduced shorts elsewhere. Leave this tuple's row values matching
# unit-number order.)
GATES = ((1, PIN["DIR_A"], "R8", 215), (2, PIN["DIR_B"], "R9", 255),
         (3, PIN["PWM"], "R10", 292))
# Q sits on the right, same side as the AND gates - it clears the body's
# height first before jogging to the shared WDOG column, same reasoning
# as before (jogging left immediately at pin height would cut through
# the body). WDX shares BX's column (B/Clr's own +5V bus, above) purely
# for visual tidiness - the two buses don't overlap in Y.
WDX = BX
pq = s.pin("U2", "13", unit=1)
# WDOG wires to the top input pin below, not the bottom one - swapped
# from the name-matches-position default so WDOG (fed from a column left
# of everything) lands on top instead of bottom - so the bus needs that
# pin's offset, same for every unit (all three sit at the same py).
_, top_py = AND2.offset("1", unit=1)
last_a_y = GATES[-1][3] - top_py
s.wire(pq, (pq[0], pq[1] + 20), (WDX, pq[1] + 20), (WDX, last_a_y))
s.label("WDOG", WDX, pq[1] + 26)
# WDOG low if U2 is out of its socket or pin 13 is open: floating, U3's
# three gate inputs could read high and pass the drive lines unwatched.
wd_rx = pq[0] - 5.08
s.place(R_, "R18", "100k", wd_rx, pq[1] + 20 + 3.81)
s.junction((wd_rx, pq[1] + 20))
r18_bot = s.pin("R18", "2")
s.wire(r18_bot, (wd_rx, r18_bot[1] + 3.81))
gnd_tap(wd_rx, r18_bot[1] + 3.81)

# DIR_A/DIR_B/PWM all arrive here via a hand-soldered pigtail from U2's
# own header pins (see the MCU-side glabels above) now - stash their
# gate-input points during the loop and wire JP5 to them, plus KICK's
# `pa` from above, once it's placed below.
gate_targets = {}
U6X = 310.0
for i, (unit, src, rref, y) in enumerate(GATES):
    top, bottom, out = GATE_PINS[unit]
    s.place(AND2, "U3", "74HCT08", U6X, y, unit=unit,
            **ic_text(U6X, y, -3.81, 5.08))
    p_a, p_b = s.pin("U3", top, unit=unit), s.pin("U3", bottom, unit=unit)
    gate_targets[src] = p_b
    s.wire((WDX, p_a[1]), p_a)
    if i < len(GATES) - 1:
        s.junction((WDX, p_a[1]))
    # boot-safe pulldown, tapped right at this gate's own bottom pin
    # instead of back near the MCU - keeps its column local to one
    # gate's height, so it never crosses another gate's approach line.
    # Runs down from there, away from this gate's own top pin 2.54mm
    # above, rather than up into it.
    rx = p_b[0] - 6
    s.place(R_, rref, "10k", rx, p_b[1] + 3.81)
    s.junction((rx, p_b[1]))
    r_bot = s.pin(rref, "2")
    s.wire(r_bot, (rx, r_bot[1] + 12))
    gnd_tap(rx, r_bot[1] + 12)

# U2 is back on this board (see its own placement note) - DIR_A/DIR_B/
# PWM/KICK reach U3/U6 by matching label straight off U2's own stubs
# now, the same mechanism WDOG already uses, instead of routing to a
# JP5 pigtail connector that no longer represents a real board edge.
targets = [pb, gate_targets[PIN["DIR_A"]], gate_targets[PIN["DIR_B"]],
           gate_targets[PIN["PWM"]]]
labels = ["KICK", "DIR_A", "DIR_B", "PWM"]
for target, label in zip(targets, labels):
    x = target[0] - (20.32 if label == "KICK" else 8)
    s.wire(target, (x, target[1]))
    s.glabel(label, x, target[1], angle=180)

# KICK is high-impedance through ESP32 reset; R12 holds U2's trigger
# input low so noise can't retrigger it and keep WDOG high.
kick_rx = pb[0] - 15.24
s.place(R_, "R12", "100k", kick_rx, pb[1] + 3.81)
s.junction((kick_rx, pb[1]))
r12_bot = s.pin("R12", "2")
s.wire(r12_bot, (kick_rx, r12_bot[1] + 3.81))
gnd_tap(kick_rx, r12_bot[1] + 3.81)

s.note("hold drive lines safe before boot", 250, 300, 1.5)


# unit 5 (shared VCC/GND) - placed below U6C (the last gate) instead of
# above everything, its own local taps same as U3's power unit. Ref/
# value beside it, not above, same reasoning as U3's power unit. Below
# was previously above (y=200), which put its GND stub right through
# U6A's own body (the first gate, at y=215) - moving past the last gate
# instead gives both stubs open space to land in, so they're shorter too.
U6D_Y = 332  # spare gate first, power unit below it
U6P_Y = U6D_Y + 40
s.place(AND2, "U3", "74HCT08", U6X, U6P_Y, unit=5,
        **pwr_text(U6X, U6P_Y))
u6_vcc, u6_gnd = s.pin("U3", "14", unit=5), s.pin("U3", "7", unit=5)
s.wire(u6_vcc, (u6_vcc[0], u6_vcc[1] - 4))
tap(u6_vcc[0], u6_vcc[1] - 4, V5)
s.wire(u6_gnd, (u6_gnd[0], u6_gnd[1] + 4))
gnd_tap(u6_gnd[0], u6_gnd[1] + 4)
decouple("C7", u6_vcc, u6_gnd, 15.24, u6_gnd[1] + 4)

# Unused fourth gate: both inputs tied low, same reasoning as U2's spare
# half above.
s.place(AND2, "U3", "74HCT08", U6X, U6D_Y, unit=4,
        **ic_text(U6X, U6D_Y, -3.81, 5.08))
u6d_a, u6d_b = s.pin("U3", "12", unit=4), s.pin("U3", "13", unit=4)
u6d_x = u6d_a[0] - 5.08
u6d_lo = max(u6d_a[1], u6d_b[1])
s.wire(u6d_a, (u6d_x, u6d_a[1]))
s.wire(u6d_b, (u6d_x, u6d_b[1]))
s.wire((u6d_x, min(u6d_a[1], u6d_b[1])), (u6d_x, u6d_lo + 3.81))
s.junction((u6d_x, u6d_lo))
gnd_tap(u6d_x, u6d_lo + 3.81)

# Discrete push-pull gate driver instead of a driver IC (see symbols.py):
# Q4 (BC337 NPN) sources from +5V, Q5 (BC327 PNP, mirrored so its
# collector points down instead of up) sinks to GND. Q4 is placed so its
# base (offset 0 from centre) lands on U6 unit 3's output height, turning
# that connection into a single straight line instead of a jog through a
# resistor. Q5 sits a short gap below, its own emitter aligning with
# Q4's once mirrored; the shared emitter then runs down to Q1's gate
# (Q1 isn't placed yet at this point in the file, but its position is
# fixed, so the offset is computed against that future position rather
# than reordering the file to place it earlier).
pu6 = s.pin("U3", GATE_PINS[3][2], unit=3)
# The real NMOS part's drain/source sit 2.54mm off centre (unlike the old
# hand-drawn symbol, which had them on the same vertical line as the
# part's own placement point) - every NMOS below is placed 2.54mm left
# of its drain/source's intended column (625) so those pins land exactly
# on it, keeping the vertical runs below straight instead of jogged.
NMOS_DX, _ = NMOS.offset("2")
DRAIN_X = 395.0  # shared column for Q1/Q2/Q3's drain/source stack
Q1_X, Q1_Y = DRAIN_X - NMOS_DX, 330.0
gate_px, gate_py = NMOS.offset("1")
q1_gate = (Q1_X + gate_px, Q1_Y - gate_py)
BJT_GAP = 5.08  # 2u emitter tie
_, npn_e_py = BJT_NPN.offset("3")
q4_y = pu6[1]
q5_y = q4_y - 2 * npn_e_py + BJT_GAP
BJT_X = 349.92  # 4u from R11 either side
# Ref/value right of the emitter-tie column (mid_x below), not on it.
BJT_TX = BJT_X + BJT_NPN.offset("3")[0] + 8.89
s.place(BJT_NPN, "Q1", "BC337", BJT_X, q4_y, ref_at=(BJT_TX, q4_y - 1.27),
        val_at=(BJT_TX, q4_y + 1.27), justify="left")
s.place(BJT_PNP, "Q2", "BC327", BJT_X, q5_y, mirror="x",
        ref_at=(BJT_TX, q5_y - 1.27), val_at=(BJT_TX, q5_y + 1.27),
        justify="left")

q4_c, q4_b, q4_e = s.pin("Q1", "1"), s.pin("Q1", "2"), s.pin("Q1", "3")
q5_c, q5_b, q5_e = s.pin("Q2", "1"), s.pin("Q2", "2"), s.pin("Q2", "3")

s.wire(q4_c, (q4_c[0], q4_c[1] - 3.81))
tap(q4_c[0], q4_c[1] - 3.81, V5)
# C9 sits at Q1's collector on the board: the gate-charge pulse otherwise
# returns through ~70mm of +5V track from C5.
C9X = q4_c[0] - 10.16  # its text clear of Q1's +5V
s.place(C_, "C9", "100n", C9X, q4_c[1] - 7.62)
s.wire(s.pin("C9", "1"), (C9X, q4_c[1] - 12.7))
tap(C9X, q4_c[1] - 12.7, V5)
s.wire(s.pin("C9", "2"), (C9X, q4_c[1] - 2.54))
gnd_tap(C9X, q4_c[1] - 2.54)
s.wire(q5_c, (q5_c[0], q5_c[1] + 3.81))
gnd_tap(q5_c[0], q5_c[1] + 3.81)

s.wire(q4_b, q5_b)
s.junction(q4_b)
s.wire(q4_e, q5_e)
s.junction(q4_e)
mid_x = q4_e[0] + 6
r13_x = 372.11
# R21 damps the emitter follower driving Q5's ~3 nF gate down a long
# track: a follower into a capacitive load can ring.
rg_x = 365.76
s.place(R_, "R21", "10R", rg_x, q1_gate[1], angle=90,
        **hres_text(rg_x, q1_gate[1]))
s.wire(q4_e, (mid_x, q4_e[1]), (mid_x, q1_gate[1]), s.pin("R21", "1"))
s.wire(s.pin("R21", "2"), q1_gate)
# The follower leaves the gate about one Vbe up when off; R13 bleeds it
# to source.
s.place(R_, "R13", "10k", r13_x, q1_gate[1] + 3.81)
s.junction((r13_x, q1_gate[1]))
r13_bot = s.pin("R13", "2")
s.wire(r13_bot, (r13_x, r13_bot[1] + 3.81))
gnd_tap(r13_x, r13_bot[1] + 3.81)

# base resistor, straight in line with U6C's output and Q4's base.
r7_x = (pu6[0] + q4_b[0]) / 2
s.place(R_, "R11", "1k", r7_x, pu6[1], angle=90, **hres_text(r7_x, pu6[1]))
s.wire(pu6, s.pin("R11", "1"))
s.wire(s.pin("R11", "2"), q4_b)

# =============================================================== drive ====
s.note("DRIVE", 395, 80, 2.8)
# Q2/Q3 are placed level with their own gate (U6 units 1/2) - gate pin
# and NMOS gate pin are both offset 0 from centre, so this turns each
# gate-to-transistor connection into one straight line.
# R19/R20 hold the 2N7000 gates low if U3 is out of its socket: a
# floating gate could pull a relay in at random.
for ref, gate_unit, pd in (("Q3", 1, "R19"), ("Q4", 2, "R20")):
    pgy = s.pin("U3", GATE_PINS[gate_unit][2], unit=gate_unit)
    # NMOS_SGD: gate is pin 2, drain 3, source 1 (see symbols.py).
    s.place(NMOS_SGD, ref, "2N7000", DRAIN_X - NMOS_DX, pgy[1])
    s.wire(pgy, s.pin(ref, "2"))
    pd_x = pgy[0] + 10.16
    s.place(R_, pd, "100k", pd_x, pgy[1] + 3.81)
    s.junction((pd_x, pgy[1]))
    pd_bot = s.pin(pd, "2")
    s.wire(pd_bot, (pd_x, pd_bot[1] + 3.81))
    gnd_tap(pd_x, pd_bot[1] + 3.81)
    ps = s.pin(ref, "1")
    s.wire(ps, (DRAIN_X, ps[1] + 3.81))
    gnd_tap(DRAIN_X, ps[1] + 3.81)

# Narrow pads: the stock 1.905mm ones leave 0.635mm between gate and drain,
# where a bridge puts MRET's 29V on the gate drive (README 6.5).
s.place(NMOS, "Q5", "IRLZ44N", Q1_X, Q1_Y,
        footprint="local:TO-220-3_Vertical_NarrowPads")
q1_drain, q1_source = s.pin("Q5", "2"), s.pin("Q5", "3")
# Gate already wired to the Q4/Q5 push-pull output above.
GND_GAP = 3.81  # 2u stub with the symbol's own 1.27
s.wire(q1_source, (DRAIN_X, q1_source[1] + GND_GAP))
gnd_tap(DRAIN_X, q1_source[1] + GND_GAP)

MRETX = 450.0
# D5 sits directly above Q1 (same x) instead of off to the side, close
# enough that the gaps here (Q1 to D5, D5 to the VSW tap) are short
# rather than stretched out - its pin 2 lands exactly on the corner
# already in Q1's drain wire above, so it taps in with a junction
# instead of its own separate run over.
D5_GAP = 10.16
s.place(DH, "D1", "SB560", DRAIN_X, q1_drain[1] - D5_GAP - 3.81, angle=270,
        footprint=SB560_FP,
        **vtext(DRAIN_X, q1_drain[1] - D5_GAP - 3.81))
d5_bottom = s.pin("D1", "2")
s.wire(q1_drain, (DRAIN_X, d5_bottom[1]), (MRETX, d5_bottom[1]))
s.junction(d5_bottom)
d5_top = s.pin("D1", "1")
VS_GAP = 3.81
s.wire(d5_top, (DRAIN_X, d5_top[1] - VS_GAP))
tap(DRAIN_X, d5_top[1] - VS_GAP, VS)
# C10: ceramic across VSW-GND at D1/Q5, so the PWM's fast edges close
# their loop locally instead of through C4 across the board.
C10X = DRAIN_X - 12.7
# 5mm pitch, like the other discs: 1uF 100V X7R at 2.5mm is reel-only.
s.place(C_, "C10", "1u 100V", C10X, d5_top[1] + 3.81)
s.wire(s.pin("C10", "1"), (C10X, d5_top[1] - VS_GAP))
tap(C10X, d5_top[1] - VS_GAP, VS)
c10_lo = s.pin("C10", "2")
s.wire(c10_lo, (C10X, c10_lo[1] + 2.54))
gnd_tap(C10X, c10_lo[1] + 2.54)

# K1/K2 rotated 90 from the real part's default orientation - coil
# (A1/A2) on the bottom row, switch (NC/NO/COM) on top, instead of
# coil-left/switch-right. NC and NO both end up on the top-left now, so
# VSW and MRET (which sit to the left) reach them directly instead of
# needing a jog on one side and a reach-around on the other; COM ends
# up top-right, reaching U5/J2 (also to the right) the same way.
# A1 (bottom-left) is closer to the FET than A2 is at this rotation, so
# it's the driven pin now (was A2) - the flyback diode's cathode still
# faces whichever pin is tied to +5V (A2 now), same rule as before,
# just the two coil pins have swapped roles.
A1_OFF = 5.08  # A1's own y offset from centre at this rotation
COMX = {}
for i, (ref, val, qref, dref) in enumerate((
        ("K1", "SRD-05VDC-SL-C", "Q3", "D2"),
        ("K2", "SRD-05VDC-SL-C", "Q4", "D3"))):
    drain_y = s.pin(qref, "3")[1]
    k_y = drain_y - A1_OFF
    # ref/value beside the body (half-width 10.16 + 1.27, left-justified),
    # not above it - matches Kicad's own placement for this part.
    s.place(RLY, ref, val, 490, k_y, angle=90,
            ref_at=(490 + 11.43, k_y - 1.27),
            val_at=(490 + 11.43, k_y + 1.27), justify="left")
    c_drive, c_5v = s.pin(ref, "A1"), s.pin(ref, "A2")
    s.wire(s.pin(qref, "3"), c_drive)

    # D2/D6 sit below the coil row now (were beside it) - centred on
    # the relay's own x so both pins land clear of the body's left/
    # right edges, at the body's own bottom edge so neither connecting
    # wire needs to travel far to clear it.
    # mirror="y" (not a 180 rotation - flips the reference/value text
    # upside down, mirror doesn't) gets the same K-right/A-left pins.
    s.place(DH, dref, "1N4148", 490, k_y + 15.24, mirror="y")
    d_k, d_a = s.pin(dref, "1"), s.pin(dref, "2")

    top_tap_y = c_5v[1] - 4
    s.wire(c_5v, (c_5v[0], top_tap_y))
    tap(c_5v[0], top_tap_y, V5)
    s.wire(c_5v, (c_5v[0], d_k[1]), d_k)
    s.junction(c_5v)

    s.wire(c_drive, (c_drive[0], d_a[1]), d_a)
    s.junction(c_drive)

    # NC ties to VSW to the left - straight, no jog, same idea as
    # before just rotated: it already points that way, clear of the
    # body.
    nc = s.pin(ref, "12")
    # A glabel, not tap(): the power arrow's text rose onto NO's MRET
    # wire one pin-pitch above.
    s.wire(nc, (nc[0] - 2.54, nc[1]))
    s.glabel("VSW", nc[0] - 2.54, nc[1], angle=180)

    # NO ties to the shared MRET column, also to the left.
    no = s.pin(ref, "14")
    s.wire(no, (MRETX, no[1]))
    # K1's NO is where the MRET column ends - a plain corner, no dot.
    if ref != "K1":
        s.junction((MRETX, no[1]))

    # COM points right now (was down) - K1's goes straight to U5 (see
    # below), K2's needs its own column up to J2, each still on its own
    # x so the two runs can't end up coincident.
    com = s.pin(ref, "11")
    comx = 515.0 + i * 10
    s.wire(com, (comx, com[1]))
    COMX[ref] = comx

s.wire((MRETX, s.pin("K1", "14")[1]), (MRETX, d5_bottom[1]))
# exactly on the vertical run (was offset +2 in x, off the wire and
# thus not actually connected to the net it names).
s.label("MRET", MRETX, d5_bottom[1] - 6)

# current sense sits to the right of K1 and below J2, clear of both,
# instead of sandwiched between them - real part puts VCC/GND top/
# bottom and IP+/IP- stacked on the left (see symbols.py), unlike the
# old placeholder's left/right split, so the wiring here is rerouted to
# match rather than forcing the part into the old layout. IP+/IP- are
# interchangeable for this design (README 4.4 - either leg works,
# current direction isn't used) - IP- (the lower pin) goes to K1 since
# K1 sits below; IP+ (the upper pin) goes to J2's MOT_1 since J2 sits
# above. FILTER (pin 6) gets its own cap to GND below (C5) - see there.
# Underneath J2 (same x) leaves ample room on every side, clear of
# MRETX (now on the far side of K1/K2, to their left) and clear of the
# relay bodies too.
U5X = 560.0
# Y chosen so IP- lands exactly on K1's own COM row (now pointing right
# after the rotation above) - straight wire instead of a jog.
U5Y = s.pin("K2", "11")[1] - 5.08
s.place(ACS, "U4", "ACS712ELCTR-05B", U5X, U5Y)
p_vcc, p_gnd = s.pin("U4", "8"), s.pin("U4", "5")
s.wire(p_vcc, (p_vcc[0], p_vcc[1] - 8.89))
tap(p_vcc[0], p_vcc[1] - 8.89, V5)
# C2 branches off above U4's ref/value text, which sits beside pin 8.
VCC_BR = (p_vcc[0], p_vcc[1] - 6.35)
s.wire(p_gnd, (p_gnd[0], p_gnd[1] + 6))
gnd_tap(p_gnd[0], p_gnd[1] + 6)

# C4/C5: the Pololu carrier this design used to sit on populated both
# of these (a 0.1uF VCC bypass, a 1nF FILTER-to-GND cap - confirmed
# against Allegro's own ACS712/ACS724 application circuit, conversation)
# - with the bare chip on a generic adapter neither exists anymore, so
# both move onto this board. Same "shunt to ground" pattern D1 uses on
# the +29V rail: splice into the pin's own wire, drop the other leg to
# a GND row of its own.
C4X = p_vcc[0] + 30  # clear of both the VIOUT and FILTER stubs below
# +3.81 (not -3.81): pin1 sits 3.81 *above* the symbol's own placement
# point (local +y flips to absolute -y - see ACS pin-layout comment
# above), so placing 3.81 *below* the target y lands pin1 exactly on
# it. Getting this backwards once put C4's pin2 (GND) on top of the
# VCC branch point instead - a dead short between the two rails.
s.place(C_, "C2", "100n", C4X, VCC_BR[1] + 3.81)
s.wire(VCC_BR, (C4X, VCC_BR[1]))
s.junction(VCC_BR)
c4_bot = s.pin("C2", "2")
# Short drop: a longer one ended on VIOUT's label row below.
s.wire(c4_bot, (c4_bot[0], c4_bot[1] + 3.81))
gnd_tap(c4_bot[0], c4_bot[1] + 3.81)

p_filter = s.pin("U4", "6")
C5X = p_filter[0] + 10
s.place(C_, "C3", "47n", C5X, p_filter[1] + 3.81)
s.wire(p_filter, (C5X, p_filter[1]))
c5_bot = s.pin("C3", "2")
s.wire(c5_bot, (c5_bot[0], c5_bot[1] + 8))
gnd_tap(c5_bot[0], c5_bot[1] + 8)

# U4 sits in K2's leg (MOT_2), level with K2's COM: K1's rise to TB4
# then starts above U4's row and K2's run never crosses it. Which leg
# carries U4 doesn't matter (README 4.4); the firmware uses |current|.
pk1 = (COMX["K1"], s.pin("K1", "11")[1])
pk2 = (COMX["K2"], s.pin("K2", "11")[1])
ip_minus = s.pin("U4", "3")
s.wire(pk2, ip_minus)
# Named, so desk.kicad_pro's Power netclass can match it by name rather
# than by an auto-generated one that a schematic edit would change.
s.label("K2_COM", pk2[0] + 2.54, pk2[1])
ip_plus = s.pin("U4", "1")

# J2 (the board-side Mini-Fit to the motor housing) is dropped from this
# sheet - see symbols.py. In its place, two 2-position screw terminals
# (motor pair, supply pair) are placed so their pins land exactly where
# J2's own two pin columns used to be, so nothing downstream needs to
# change: same reasoning J2 always had for sitting here (above and to
# the right of U5, ample room, MOT_1/MOT_2 each get their own column on
# the way up).
# Mirrored about pin 1, so one pitch lower to keep the body where it was.
s.place(TERM2, "TB4", "motor pair", 559.74, 119.05 + 2.54, mirror="x",
        ref_at=(559.74, 116.84), val_at=(559.74, 124.46))
# mirror="y": TB2's wire goes right (into the SUPPLY chain), not left -
# unmirrored, its pins (and so its body) would sit on the wrong side,
# putting that wire through TB2 itself instead of clear of it. Moved
# right of where J2's own pin 3/4 column used to be (12.7mm from TB1,
# same as a single 2x2 connector's own column spacing) for clearance -
# no longer one physical part, no reason to sit that close.
s.place(TERM2, "TB5", "supply pair", 605.07, 119.05, mirror="y")
# MOT_n is circuit n (README 1.6, which matches Molex's own numbering
# and so the plug's pin numbers). TB4's order is free (the pigtail is
# wired by its silkscreen label): MOT_2 on pin 1 saves the board's only
# signal via.
j2_mota, j2_motb = s.pin("TB4", "1"), s.pin("TB4", "2")  # mirrored: pin 1 below
j2_vsw, j2_gnd = s.pin("TB5", "1"), s.pin("TB5", "2")
s.wire(pk1, (pk1[0], j2_motb[1]), j2_motb)
s.wire(ip_plus, (ip_plus[0], j2_mota[1]), j2_mota)
# GND_Y (defined properly below, with the rest of SUPPLY's grounds) is
# used here too so TB2's own GND symbol lines up with that whole row
# instead of sitting at its own, different height.
GND_Y = j2_vsw[1] + 16.0
# Straight diagonal before (different x AND y, no bend) - now a proper
# jog: across first, then down.
s.wire(j2_gnd, (j2_gnd[0] + 6, j2_gnd[1]), (j2_gnd[0] + 6, GND_Y))
gnd_tap(j2_gnd[0] + 6, GND_Y)

# W1: the motor pigtail - 4-conductor, bare wire at this end (into
# TB1/TB2), a real Mini-Fit Jr plug (J2) at the other, crimped on
# rather than soldered to the board (see conversation - J2/J3 were
# dropped from the sheet entirely at first, on the reasoning that the
# net-link to J1/J4 was the only thing missing; it isn't - the plug
# itself is a real part, distinct from J1's own fixed receptacle in
# the motor housing, and belongs on the page like J1/J4 already are).
# J2 between TB4 and TB5 on their row, as J1 between TB1/TB2.
J2X, J2Y = 581.5, 119.38
place_with_note(CONN, "J2", "on pigtail", J2X, J2Y,
                "plug crimped here, mates with J3", (J2X, J2Y - 12.7),
                on_board=False)
j2p_mota, j2p_motb = s.pin("J2", "2"), s.pin("J2", "1")
j2p_vsw, j2p_gnd = s.pin("J2", "3"), s.pin("J2", "4")

# J2's pins 1/2 (and 3/4) share one x column, 2.54mm apart - rising
# either one of a pair straight into its own pin means that rise's
# column passes right through the OTHER pin's position too (not just
# near it: J2's own pin spacing is tiny next to the rise's height, so
# the sibling pin always ends up sitting partway along the same
# line). Both pins in a pair get their own jog column instead, clear
# of the shared pin column and of each other, so neither rise runs
# right over the sibling pin's own point - each still leaves a single
# T-touch where the far pin's own label stub crosses the near pin's
# rise (unavoidable at this pitch with a simple two-bend path; no
# junction drawn there, so no short - same kind of crossing already
# accepted elsewhere on this sheet, see find_crossings.py's baseline).
pigtail_pair(j2p_motb, j2p_mota, j2_motb, j2_mota)
pigtail_pair(j2p_vsw, j2p_gnd, j2_vsw, j2_gnd)

# J2's own pins carry the pigtail onward to J1 (see LEG) with the same
# matching-glabel mechanism as before - now attached to the plug
# itself, not to the board's screw terminals.
s.wire(j2p_mota, (j2p_mota[0] - 2.54, j2p_mota[1]))
s.glabel("MOT_2", j2p_mota[0] - 2.54, j2p_mota[1], angle=180)
s.wire(j2p_motb, (j2p_motb[0] - 2.54, j2p_motb[1]))
s.glabel("MOT_1", j2p_motb[0] - 2.54, j2p_motb[1], angle=180)
s.wire(j2p_vsw, (j2p_vsw[0] + 2.54, j2p_vsw[1]))
s.glabel("VIN", j2p_vsw[0] + 2.54, j2p_vsw[1])
s.wire(j2p_gnd, (j2p_gnd[0] + 2.54, j2p_gnd[1]))  # see j3p_gnd, HANDSET
s.glabel("GND", j2p_gnd[0] + 2.54, j2p_gnd[1])
s.note("W1: pigtail, 4-cond, bare wire into TB4/TB5", j2p_motb[0] - 6, J2Y - 17, 1.0)

# ============================================================== supply ====
# Moved here (next to TB2) instead of its own block elsewhere on the
# sheet, and wired to TB2.1 with a literal wire instead of a same-named
# VSW tap - this is the actual, physical entry point for the incoming
# supply, so drawing it as a real connection is more accurate than an
# abstract label match (used everywhere else VSW is needed, which is
# still the right call there - this is the one spot that's the source,
# not just another consumer). One flattened chain, left to right, all on
# the same rail y (TB2.1's own height) so the whole 29V-to-5V path is a
# single straight line, no jogs. Horizontal spacing standardized to GAP
# between facing pins (not component centres, which would leave visibly
# uneven gaps given how much each part's own width differs).
s.note("SUPPLY", j2_vsw[0] + 15, 80, 2.8)

# JP6 (power pigtail, the mate for U2's now-removed off-board power
# feed) removed - see the note above CONTROLLER. It only ever re-tapped
# +5V/+3V3/GND onto already-global rails with no other job, so nothing
# takes its place: those rails are already reachable everywhere via
# plain tap()/gnd_tap() calls, same as before.

SY = j2_vsw[1]
GAP = 25.4  # one SUPPLY pitch between facing pins
# F1 (fuse) removed entirely - the wall supply already current-limits
# (CLAUDE.md's own hard invariant: that limit is the desk's only
# collision protection, already relied on elsewhere in this design), so
# a fuse adds little on top of it while being one more embedded part to
# replace if it ever blows. The OEM desk never had one either. PS1 (the
# wall-supply/AC-DC module) itself now lives in the LEG section - it's
# physically inside the motor housing, not on this board.
D1X = j2_vsw[0] + GAP
# angle=270: TVS's real symbol has horizontal pins natively (see
# symbols.py) - rotated here so pin 1 lands on the SY rail and pin 2
# drops straight to GND_Y, same shunt-to-ground topology as before.
s.place(TVS, "D4", "P6KE36CA", D1X, SY + 3.81, angle=270,
        **vtext(D1X, SY + 3.81))
# D8: series Schottky, reverse-polarity protection. TB5 is a pigtail
# terminal, so a swapped supply pair would otherwise put -29 V on every
# rail (through Q5's body diode and D1 into VSW). Costs ~0.45 V at 1.8 A.
# Upstream of D4/C4 so they only ever see the right polarity.
D8X = j2_vsw[0] + 10.16 + 3.81  # 4u in, 3u out
s.place(DH, "D8", "SB560", D8X, SY, mirror="y",
        footprint=SB560_FP)
s.wire(j2_vsw, s.pin("D8", "2"))
s.wire(s.pin("D8", "1"), s.pin("D4", "1"))

C1X = D1X + GAP
s.place(CP_, "C4", "220u 63V", C1X, SY + 3.81,
        footprint="Capacitor_THT:CP_Radial_D10.0mm_P5.00mm")

U1X = C1X + GAP + 12.7  # VIN sits 12.7mm left of centre
s.place(BUCK, "U5", "LM2576HVS-5.0 29V-5V", U1X, SY + 2.54,
        **ic_text(U1X, SY + 2.54, -10.16, 5.08))
fb_x = U1X + 12.7  # FB sits 12.7mm right of centre, same y as VIN

C2X = fb_x + GAP + 10
# Footprint matches the part bought (Samwha RD1V477M10016BB: 10x16mm,
# 5mm lead pitch, 35V), not the 8mm can first drawn.
s.place(CP_, "C5", "470u 35V", C2X, SY + 3.81,
        footprint="Capacitor_THT:CP_Radial_D10.0mm_P5.00mm")

# Every ground drop in this section (GND_Y, set above with J2's own)
# lands on the same row - still its own symbol per drop, not a shared
# bus (see conversation) - purely so they visually line up instead of
# ending at whatever y each component's own pin happens to be at. It's
# below every pin that drops to it (the lowest, D1's, sits at SY+12.7)
# so every drop wire approaches from above - the direction gnd_tap()'s
# own short continuation expects; a row above any of these pins would
# backtrack into the wire just drawn (KiCad sees that as a second,
# overlapping segment).

d1_lo = s.pin("D4", "2")
s.wire(d1_lo, (d1_lo[0], GND_Y))
gnd_tap(d1_lo[0], GND_Y)

s.wire(s.pin("D4", "1"), s.pin("C4", "1"))
c1_hi = s.pin("C4", "1")

c1_lo = s.pin("C4", "2")
s.wire(c1_lo, (c1_lo[0], GND_Y))
gnd_tap(c1_lo[0], GND_Y)

s.wire(c1_hi, s.pin("U5", "1"))
# The incoming supply IS the motor rail (README 4: "PSU 29V -- VSW rail").
# This tap is what joins the two: without it the input side was its own
# net and K1/K2/D1's VSW taps connected to nothing but each other, so the
# motor had no supply on the first fab board (README 5).
s.junction(c1_hi)
s.wire(c1_hi, (c1_hi[0], c1_hi[1] - 3.81))
tap(c1_hi[0], c1_hi[1] - 3.81, VS)

u1_out = s.pin("U5", "2")
u1_gnd = s.pin("U5", "3")
u1_fb = s.pin("U5", "4")
u1_onoff = s.pin("U5", "5")

s.wire(u1_gnd, (u1_gnd[0], GND_Y))
gnd_tap(u1_gnd[0], GND_Y)

# ~ON/OFF floating is not a valid state - tied low for always-on.
s.wire(u1_onoff, (u1_onoff[0], GND_Y))
gnd_tap(u1_onoff[0], GND_Y)

# OUT is the SWITCH node of a buck converter, not a regulated 5V: it
# needs L1 in series to the output cap and D7 (Schottky catch diode,
# cathode on the switch node) to ground. The first fab board had OUT
# wired straight to +5V/FB/C5 with neither part, and C5 sat at ~1V
# (README 5). FB senses the 5V side, after L1 - FB and C5's own top pin
# share a y (both = SY), so that stays one straight line and L1's far
# end taps up into it.
c2_hi = s.pin("C5", "1")
s.wire(u1_fb, c2_hi)
BUCK_SWX = u1_out[0] + 10.16
sw = (BUCK_SWX, u1_out[1])
s.place(DH, "D7", "SB560", BUCK_SWX, u1_out[1] + 3.81, angle=270,
        footprint=SB560_FP,
        **vtext(BUCK_SWX, u1_out[1] + 3.81, dx=-3.81))  # L1's text is right
d7_k, d7_a = s.pin("D7", "1"), s.pin("D7", "2")
s.wire(d7_a, (d7_a[0], GND_Y))
gnd_tap(d7_a[0], GND_Y)
L1X = BUCK_SWX + 13.97  # 4u from the SW node to L1
s.place(L_, "L1", "330u", L1X, u1_out[1], angle=90,
        **hres_text(L1X, u1_out[1], below=True))  # FB runs just above
l1_a, l1_b = sorted((s.pin("L1", "1"), s.pin("L1", "2")))
s.wire(u1_out, sw, l1_a)
s.junction(sw)
s.label("SW", u1_out[0] + 1.27, u1_out[1])
s.wire(l1_b, (l1_b[0], u1_fb[1]))
s.junction((l1_b[0], u1_fb[1]))
s.junction(c2_hi)
# R24: a link (a wire, or 0R) between the buck's own output node and the
# +5V rail. Lifted, U5 can be proven on its own before the devkit and the
# logic see it, or +5V fed from a bench supply.
s.label("5V_BUCK", c2_hi[0] + 5.08, c2_hi[1])
s.place(R_, "R24", "0R link", c2_hi[0], c2_hi[1] - 7.62)
s.wire(c2_hi, s.pin("R24", "2"))
r24_top = s.pin("R24", "1")
tap(r24_top[0], r24_top[1], V5)

c2_lo = s.pin("C5", "2")
s.wire(c2_lo, (c2_lo[0], GND_Y))
gnd_tap(c2_lo[0], GND_Y)

# D9: nothing else limits +5V if 29V reaches it - U5's VSW and switch pins
# are 0.6mm apart (a hand-soldering bridge), or its switch fails short -
# and that rail feeds the devkit, U2, U3, U4 and Q5's gate drive. The TVS
# clamps, the supply's 1.8A limit holds it there, and once it fails short
# +5V sits at 0V: everything off, relays released, the brake state.
D9X = C2X + GAP
s.place(TVS, "D9", "P6KE6.8CA", D9X, SY + 3.81, angle=270,
        **vtext(D9X, SY + 3.81))
s.wire(c2_hi, s.pin("D9", "1"))
d9_lo = s.pin("D9", "2")
s.wire(d9_lo, (d9_lo[0], GND_Y))
gnd_tap(d9_lo[0], GND_Y)

# R4/R5 (the current-sense divider) moved next to U2's own ISENSE pin
# in CONTROLLER, wired there with a literal wire instead of a matching
# label - see that section. VIOUT (this pin) just needs a dead-end stub
# of its own now, matching label, same mechanism WDOG uses.
p_out = s.pin("U4", "7")
s.wire(p_out, (p_out[0] + 2.54, p_out[1]))
s.glabel("VIOUT", p_out[0] + 2.54, p_out[1])


# ================================================================= leg ====
# SW1/D5 (top-limit branch) and SW2/D6 (bottom-limit branch) each form a
# tight switch+diode column, halfway between M1 and J1, instead of the
# old side-by-side ladder above/below M1. Both parts in a column are
# horizontal (pins left/right) - M1 is left unrotated too (the "M" in
# its own graphics would render sideways otherwise), so every pin in
# this section points left or right, never up/down.
# Box tightened to actual content (was a lot looser: 330-600 x 385-500)
# and the whole section shifted down and left to make room for HANDSET
# to its right.
s.note("LEG (unmodified)", 358, 435, 2.8)
s.box(358, 440, 475, 513)

s.place(MOT, "M1", "2R5 winding", 366.08, 476, on_board=False)
m1_plus, m1_minus = s.pin("M1", "1"), s.pin("M1", "2")

# J1 - the far end of the motor pigtail (J2, see SUPPLY, is the near
# end - same Molex Mini-Fit Jr, same Conn_02x02_Top_Bottom part, see
# symbols.py), sitting where it actually is: inside the leg, wired
# straight to this section's own motor leads and to the PSU below,
# instead of a same-named-label match that was never actually connected
# to anything ("global" only means "matches by text anywhere on THIS
# sheet" - see NETLIST.md, this is what fixed J1-to-M1). J1-to-J2 is a
# real, separate piece of off-board cable, not something a wire could
# legitimately be drawn across, so that hop is a label-match instead
# (see SUPPLY/DRIVE, J2's own pins).
J1X, J1Y = 420.0, 476.0
# val_at pushed further down than the library's own default (5.08) - two
# lines now, and the default clearance was tuned for one, sitting right
# against the body.
place_with_note(CONN, "J3", "in motor housing", J1X, J1Y,
                "mates with board pigtail (TB4/TB5)", (J1X, J1Y + 22.2),
                on_board=False)
j1_mot1, j1_mot2 = s.pin("J3", "1"), s.pin("J3", "2")
j1_vsw, j1_gnd = s.pin("J3", "3"), s.pin("J3", "4")
# Pins 1/2's own wire down to SW3/SW4 arrives vertically (last segment),
# so this branch escapes sideways (dx1) before rising - going straight
# up would run back along that same column. Pins 3/4's wire from PSU1
# arrives horizontally, so no escape needed there.
# Escaping right (toward vsw/gnd) put both stubs inside J1's own body
# outline (its rectangle starts right at the pin edge) - left is clear
# all the way past SW3/D3 (their own wire leaves at a different y, not
# this one), so both escape that way instead.
# Straight out of each pin on its own row, the same shape as J2's labels.
for pin_, net in ((j1_mot1, "MOT_1"), (j1_mot2, "MOT_2")):
    s.wire(pin_, (pin_[0] - 2.54, pin_[1]))
    s.glabel(net, pin_[0] - 2.54, pin_[1], angle=180)
    s.junction(pin_)
s.note("W1 (cont'd): from J2, SUPPLY", j1_mot1[0] - 26, j1_mot1[1] - 3.5,
       1.0)

# SW3/SW4 sit a bit clear of M1's own pin row (EXTRA) instead of right
# on top of it - the M1 wire picks up a small bend to get there instead
# of landing dead straight. D3/D4 stay GAP further out again from their
# own switch, same spacing as before. mirror="y" (not a 180 rotation)
# puts the diode's cathode on the J1 side - a rotation would also flip
# the reference/value text upside down, mirror doesn't.
SWX = 390.0
EXTRA = 8.0
GAP = 12.0
# Each tie's long vertical run sits on a bus 50mil clear of both SWx's
# and Dx's own pins, rather than jogging in right off one of them - a
# short stub connects the bus back to each component's actual pin. M1
# (or J1, on the far side) ties into the same bus point, so each bus/
# row intersection is a real 3-way junction.
OUTSET = 1.27

s.place(LIM, "SW1", "end stop", SWX, m1_plus[1] - EXTRA, on_board=False)
s.place(DH, "D5", "bypass", SWX, m1_plus[1] - EXTRA - GAP, mirror="y",
        on_board=False)
sw3_l, sw3_r = s.pin("SW1", "1"), s.pin("SW1", "2")
d3_k, d3_a = s.pin("D5", "1"), s.pin("D5", "2")
lbus, rbus = sw3_l[0] - OUTSET, sw3_r[0] + OUTSET
sw3_lp, sw3_rp = (lbus, sw3_l[1]), (rbus, sw3_r[1])
s.wire(m1_plus, (m1_plus[0], sw3_lp[1]), sw3_lp)
s.wire(sw3_lp, sw3_l)
s.wire(sw3_lp, (lbus, d3_a[1]), d3_a)
s.junction(sw3_lp)
s.wire(sw3_r, sw3_rp)
s.wire(sw3_rp, (rbus, d3_k[1]), d3_k)
s.wire(sw3_rp, (j1_mot1[0], sw3_r[1]), j1_mot1)
s.junction(sw3_rp)

s.place(LIM, "SW2", "end stop", SWX, m1_minus[1] + EXTRA, on_board=False)
s.place(DH, "D6", "bypass", SWX, m1_minus[1] + EXTRA + GAP, mirror="y",
        on_board=False)
sw4_l, sw4_r = s.pin("SW2", "1"), s.pin("SW2", "2")
d4_k, d4_a = s.pin("D6", "1"), s.pin("D6", "2")
sw4_lp, sw4_rp = (lbus, sw4_l[1]), (rbus, sw4_r[1])
s.wire(m1_minus, (m1_minus[0], sw4_lp[1]), sw4_lp)
s.wire(sw4_lp, sw4_l)
s.wire(sw4_lp, (lbus, d4_a[1]), d4_a)
s.junction(sw4_lp)
s.wire(sw4_r, sw4_rp)
s.wire(sw4_rp, (rbus, d4_k[1]), d4_k)
s.wire(sw4_rp, (j1_mot2[0], sw4_r[1]), j1_mot2)
s.junction(sw4_rp)

# PSU (see symbols.py) mirrored so its output faces J1 (to its left) and
# mains faces further right/away - 50mil below J1's own Y (not J1Y
# itself, nor j1_vsw's) since that's the one offset, still on-grid,
# that actually lines the two bodies up.
PSUX = j1_vsw[0] + 20
s.place(PSU, "PSU1", "29V 1.8A 52W", PSUX, J1Y + 1.27, mirror="y",
        on_board=False)
# Neither Vout pin lands on its own J1 pin's row (both are 1.27mm off,
# in opposite directions) - each jog bends at the horizontal midpoint
# between the two connectors instead of hugging one end, so both wires
# read the same way.
psu_plus, psu_minus = s.pin("PSU1", "6"), s.pin("PSU1", "3")
midx = (psu_plus[0] + j1_vsw[0]) / 2
s.wire(psu_plus, (midx, psu_plus[1]), (midx, j1_vsw[1]), j1_vsw)
s.wire(psu_minus, (midx, psu_minus[1]), (midx, j1_gnd[1]), j1_gnd)
pigtail_break(j1_vsw, "VIN", None, 0, 16, 6)
pigtail_break(j1_gnd, "GND", None, 0, -16, 6)  # see j2_gnd, SUPPLY

# Mains L/N - power.kicad_sym's generic "AC" flag reused per instance
# (see symbols.py), same mechanism as this design's own +5V/VSW/GND taps.
# Both flags land on the same row, side by side, instead of stacked
# 5.08mm apart directly above their own pins - at that spacing the two
# flags' own circles overlapped each other. N jogs over to sit next to
# L; the tap()/gnd_tap() convention of ending 1mm short of the flag's
# own placement point (so the wire reaches the pin, not just the
# stub) applies here too - the previous version skipped that last
# 1mm and left both flags actually disconnected.
# AC_FLAG's own pin sits exactly at its placement point (unlike
# GNDS/RAILS' tap()/gnd_tap() convention, which places the flag 1mm
# past the wire's end on purpose) - so the wire's endpoint and the
# flag's placement must be the same point, not offset from each other.
psu_l, psu_n = s.pin("PSU1", "1"), s.pin("PSU1", "2")
FLAGY = psu_l[1] - 7.62
s.wire(psu_l, (psu_l[0], FLAGY))
s.place(AC_FLAG, _uref(), "L", psu_l[0], FLAGY, hide_ref=True)
s.wire(psu_n, (psu_n[0] + 8, psu_n[1]), (psu_n[0] + 8, FLAGY))
s.place(AC_FLAG, _uref(), "N", psu_n[0] + 8, FLAGY, hide_ref=True)

# ============================================================= handset ====
# DOWN/UP rockers as found (README S2.5), side by side the same way the
# real buttons are (down left, up right) - and facing each other, so
# their two shared contacts (pins 1/3, the pair every rocker shares -
# yellow/white in S1.4) tie together with a plain direct wire instead of
# needing a bus/offset column. COM (pin 2, what the box actually reads
# via J3 as a dry contact - see CONTROLLER) ends up facing outward on
# both: DOWN's default orientation already puts it on the left, UP needs
# mirror="y" (not a 180 rotation - flips the reference/value text too)
# to put it on the right, facing J4.
DOWN_X = 545.0
UP_X = 565.0
SWY = 476.0
# Same box size as LEG's (117 x 73) - not just each tightened to its own
# content, matching sizes side by side reads a lot calmer.
s.note("HANDSET (unmodified)", 520, 435, 2.8)
s.box(520, 440, 637, 513)

s.place(ROCKER, "SW3", "rocker", DOWN_X, SWY, on_board=False)
s.place(ROCKER, "SW4", "rocker", UP_X, SWY, mirror="y", on_board=False)
down_a, down_com, down_c = s.pin("SW3", "1"), s.pin("SW3", "2"), s.pin("SW3", "3")
up_a, up_com, up_c = s.pin("SW4", "1"), s.pin("SW4", "2"), s.pin("SW4", "3")
s.wire(down_a, up_a)
s.wire(down_c, up_c)

J4X = UP_X + 45
# val_at pushed further down than the library's own default (5.08), same
# reasoning as J1 - two lines now, not one.
# J4 sits 2u below the rockers' row so pin 1's wire from SW4 arrives
# from above and both labels leave straight out, as at J3 in LEG.
J4Y = SWY + 5.08
place_with_note(CONN, "J4", "in handset", J4X, J4Y,
                "mates with board pigtail (TB1/TB2)", (J4X, J4Y + 22.2),
                on_board=False)
j4_1, j4_2, j4_3, j4_4 = (s.pin("J4", str(n)) for n in (1, 2, 3, 4))

s.wire(up_com, (j4_1[0], up_com[1]), j4_1)

# The shared contacts each branch to J4 from the midpoint of the tie
# between SW3 and SW4 - not from either rocker's own pin - then wrap
# clear around UP's body (one over the top, one under the bottom) to
# reach it, same as DOWN's COM below.
mid_a = ((down_a[0] + up_a[0]) / 2, down_a[1])
mid_c = ((down_c[0] + up_c[0]) / 2, down_c[1])
s.junction(mid_a)
s.junction(mid_c)

TOPY = SWY - 15.0
s.wire(mid_a, (mid_a[0], TOPY), (j4_3[0], TOPY), j4_3)
BOTY_C = SWY + 12.0
s.wire(mid_c, (mid_c[0], BOTY_C), (j4_4[0], BOTY_C), j4_4)

# DOWN's COM has to get past UP's own body to reach J4 too - wraps
# under, further out than the shared-C wire above.
BOTY_COM = SWY + 20.0
s.wire(down_com, (down_com[0], BOTY_COM), (j4_2[0], BOTY_COM), j4_2)

# W2 (cont'd): each label leaves its own pin on its own row, short, so
# none of them sit across the wires arriving at the other pins. J4.1's
# row already carries UP's COM in from the left, so HND_A steps up one
# row first. Value text above sits below every wire (val_at, SWY + 24):
# the arrivals into pins 2 and 4 run vertically through the space
# directly under the body.
# mid_a/mid_c -> +3V3/GND pairing is provisional, like MOT_1/MOT_2's own
# order (see SUPPLY) - README doesn't pin down which OEM throw (NC vs
# NO) is which conductor; swap the two glabels below if bring-up shows
# the dry-contact reading inverted, nothing else needs to change.
s.note("W2 (cont'd): from J1, elsewhere on this sheet", j4_1[0] - 45, j4_1[1] - 25.58, 1.0)
for pin_, net, dx in ((j4_1, "HND_A", -2.54), (j4_2, "HND_B", -2.54),
                      (j4_3, "+3V3", 2.54),
                      (j4_4, "GND", 2.54)):
    s.wire(pin_, (pin_[0] + dx, pin_[1]))
    s.glabel(net, pin_[0] + dx, pin_[1], angle=180 if dx < 0 else 0)
    s.junction(pin_)

# ========================================================== insurance ====
# Mostly unpopulated footprints (dnp) so that a later discovery is a solder
# job, not a new board. Fitted: R24 (the +5V link, in SUPPLY) and the
# VSENSE divider.
G = 1.27
s.note("INSURANCE (mostly unpopulated)", 50 * G, 176 * G, 2.8)
# Spare GPIOs off U1, by label like the drive lines. GPIO7 carries VSENSE.
SPARE = {7: "VSENSE", 1: "GPIO1", 8: "GPIO8", 11: "GPIO11", 12: "GPIO12",
         13: "GPIO13", 14: "GPIO14"}
for g, name in SPARE.items():
    p = s.pin("U1", GPIO_PIN[g])
    side = 1 if p[0] > 90 else -1
    x = p[0] + side * STUB_LEN
    s.wire(p, (x, p[1]))
    s.glabel(name, x, p[1], angle=0 if side > 0 else 180)
# GPIO6 (watchdog readback) gets a short stub and a local label: a full
# stub would run under R15's text.
p6 = s.pin("U1", GPIO_PIN[6])
s.wire(p6, (p6[0] + 2.54, p6[1]))
s.label("WDOG_RB", p6[0] + 2.54, p6[1])
# VSENSE: VSW / 11 into ADC1 (29V -> 2.6V), to see the supply sag into its
# current limit directly. At D4's ~50V clamp the pin's clamp diode takes
# ~10uA through R22.
s.place(R_, "R22", "100k", 55 * G, 186 * G)
s.place(R_, "R23", "10k", 55 * G, 194 * G)
s.place(C_, "C11", "100n", 62 * G, 193 * G)
tap(55 * G, 183 * G, VS)
s.wire(s.pin("R22", "2"), (55 * G, 190 * G), s.pin("R23", "1"))
s.wire((55 * G, 190 * G), (62 * G, 190 * G), (68 * G, 190 * G))
s.junction((55 * G, 190 * G))
s.junction((62 * G, 190 * G))
s.glabel("VSENSE", 68 * G, 190 * G)
gnd_tap(*s.pin("R23", "2"))
gnd_tap(*s.pin("C11", "2"))
# I2C pull-ups, for a ToF module whose own are too weak down a long cable.
for ref, x, net in (("R25", 80 * G, "SDA"), ("R26", 90 * G, "SCL")):
    s.place(R_, ref, "4k7", x, 186 * G, dnp=True)
    tap(*s.pin(ref, "1"), V3)
    bot = s.pin(ref, "2")
    s.wire(bot, (bot[0] + 5.08, bot[1]))
    s.label(net, bot[0] + 5.08, bot[1])
# WDOG readback: WDOG * 2/3 into GPIO6 (5V -> 3.3V), so a boot self-test
# can see WDOG stuck high (R7 open, C1 or D10 shorted) - nothing else
# would. Never R27 without R28: 5V would reach GPIO6 through 10k.
s.place(R_, "R27", "10k", 80 * G, 204 * G, dnp=True)
s.place(R_, "R28", "20k", 80 * G, 212 * G, dnp=True)
wtop = s.pin("R27", "1")
s.wire(wtop, (wtop[0], wtop[1] - 2.54))
s.label("WDOG", wtop[0], wtop[1] - 2.54)
s.wire(s.pin("R27", "2"), (80 * G, 208 * G), s.pin("R28", "1"))
s.wire((80 * G, 208 * G), (86 * G, 208 * G))
s.junction((80 * G, 208 * G))
s.label("WDOG_RB", 82 * G, 208 * G)
gnd_tap(*s.pin("R28", "2"))
# C12 across the motor pair at TB4: room for an EMI cap (or RC) if the
# brushed motor's noise or relay arcing shows up on the bench. 10n at most:
# MRET swings 0-29V at 20 kHz, so Q5 hard-charges it every cycle
# (100n would add ~0.84 W in Q5).
s.place(C_, "C12", "10n 100V", 115 * G, 190 * G, dnp=True,
        footprint="Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm")
for pin_, net in (("1", "MOT_1"), ("2", "MOT_2")):
    pp = s.pin("C12", pin_)
    s.wire(pp, (pp[0] - 5.08, pp[1]))
    s.glabel(net, pp[0] - 5.08, pp[1], angle=180)
# J5: the spare GPIOs, 3V3, GND and 5V on a header. 5V last, beside GND,
# so a slipped jumper can't put 5V on a GPIO or on 3V3.
s.place(HDR9, "J5", "spare GPIO", 140 * G, 190 * G, dnp=True,
        ref_at=(144 * G, 186 * G), val_at=(144 * G, 188 * G), justify="left")
for i, net in enumerate(("GPIO1", "GPIO8", "GPIO11", "GPIO12", "GPIO13",
                         "GPIO14", "+3V3", "GND", "+5V"), start=1):
    pp = s.pin("J5", str(i))
    s.wire(pp, (pp[0] - 5.08, pp[1]))
    s.glabel(net, pp[0] - 5.08, pp[1], angle=180)

notes = [
    "SIMPLE IN-LINE DRIVE.  The box sits in the 4-core cable and owns the winding permanently.",
    "Reverting is physical:   motor - box - handset   becomes   motor - handset.",
    "",
    "The handset is no longer in the motor circuit.  It is fed 3V3 and its rockers are read as",
    "dry contacts - high at rest through the OEM NC contact, low when pressed.  Because 29V can",
    "never appear on those conductors, no clamp diodes are needed.",
    "",
    "4-pin Mini-Fit Jr (circuit = Molex pin number, README 1.6):",
    "    circuit 1 = MOT_1      circuit 3 = supply +  (VIN)",
    "    circuit 2 = MOT_2      circuit 4 = supply -",
    "The board is direction-neutral: which relay raises the desk is set in desk.yaml",
    "(relay_up / relay_down), as is which rocker is which.  Only the supply pair's",
    "polarity matters, and D8 blocks it if reversed.",
    "",
    "K1 / K2 reproduce the OEM rest behaviour:",
    "    both off  ->  both winding ends on VSW  =  BRAKE",
    "    K1 on -> MOT_1 to MRET,  K2 on -> MOT_2 to MRET  (the other end stays on VSW)",
    "No combination of relay states can short the supply; there is no shoot-through failure mode.",
    "",
    "SEQUENCING: relays change state only with Q5 off and current decayed (~50ms).  On a watchdog",
    "trip Q5 turns off in microseconds while the relays take milliseconds to release, so the",
    "contacts open with no supply current, though still on the motor's back-EMF.  Loss of drive",
    "is brake (both relays off), and the spindle is self-locking, holding the load unpowered.",
    "",
    "U4 sits in the motor leg so it reads current during freewheel as well as during the PWM",
    "on-time, which a low-side shunt would not.  ISENSE must be on ADC1 (ADC2 dies with WiFi).",
    "R8 / R9 / R10 must sit on non-strapping GPIOs.",
]
for i, t in enumerate(notes):
    if t:
        s.note(t, 55, 472 + i * 4.0, 1.7)

# Guarded so the find_*.py checkers (which `import sch` via _trace.py
# purely for its layout side effects, not this file write) don't leave a
# stray desk.kicad_sch behind in this directory every time they run.
if __name__ == "__main__":
    # Output lives one level up (schematics/) - this directory holds only
    # the generator and its dependencies; the .kicad_sch/.pdf/.svg are
    # the human-facing result. Optional path arg lets the Makefile
    # target it there explicitly; a bare `python3 sch.py` still writes
    # alongside the generator for a quick manual check.
    out_path = sys.argv[1] if len(sys.argv) > 1 else "desk.kicad_sch"
    open(out_path, "w").write(s.render())
    print(f"wrote {out_path}")
