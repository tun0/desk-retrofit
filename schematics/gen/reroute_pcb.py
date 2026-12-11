#!/usr/bin/env python3
"""Strip routing from ../desk.kicad_pcb and re-route it from scratch.

For experimenting with placement: drag footprints around in KiCad's PCB
editor (or move them via the pcbnew API), save, then run this script. It
throws away all existing tracks/vias/zones, re-routes with Freerouting,
widens any undersized SMD-fanout stub and drops any single-layer
dangling via Freerouting's own fanout stage leaves behind, and refills
both ground pours plus a keepout around every mounting hole
(MOUNTING_HOLE_KEEPOUT_MM) - the same manual sequence this session used
for every placement change, now in one command.

Does NOT touch footprint positions, the board outline, or anything else -
only tracks, vias, and zones (the two GND pours and the mounting-hole
keepouts). Re-run after every placement change you want to test.

Usage (from schematics/gen/):
    python3 reroute_pcb.py [--passes N] [--pcb PATH]

Requires:
    - Freerouting jar installed at the path below (KiCad plugin manager,
      "Freerouting" plugin)
    - Java on PATH
    - pcbnew Python module (comes with the KiCad install)

Implementation note: each pcbnew-touching step below runs as its own
`python3 -c ...` subprocess rather than inline in this process. Chaining
multiple LoadBoard/Remove/Export/Import calls within a single long-lived
pcbnew session corrupts the SWIG bindings after a few operations (this
KiCad build) - AttributeErrors on a previously-fine BOARD object, for no
apparent reason tied to code order. One pcbnew call per process sidesteps
it entirely, matching how this whole PCB layout was developed by hand.
"""
import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile

PCB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "desk.kicad_pcb"))
# .kicad_pro is gitignored (never version-controlled) - it holds real,
# hand-set DRC rules (0.4mm clearance etc.) that don't live in the .kicad_pcb
# itself. Loading a board from one path and Save()-ing it to another where a
# .kicad_pro already exists causes pcbnew to silently overwrite that project
# file with in-memory defaults (observed directly: min_clearance 0.4 -> 0.0,
# min_track_width 0.5 -> 0.2, after nothing more than a LoadBoard+Save
# round-trip through a temp copy). Since there's no git history to recover
# it from, back it up before touching anything and restore it unconditionally
# when done, regardless of what pcbnew's Save() calls did to it.
PRO_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "desk.kicad_pro"))
FREEROUTING_JAR = os.path.expanduser(
    "~/.local/share/kicad/10.0/3rdparty/plugins/"
    "app_freerouting_kicad-plugin/jar/freerouting-2.3.0.jar"
)

# Defaults only: main() overwrites these from the board's .kicad_pro
# Default netclass (_load_netclass). ExportSpecctraDSN always writes generic 0.2mm/0.2mm/0.6mm-0.3mm-via
# defaults regardless of the actual netclass, so these get patched in.
TRACK_WIDTH_MM = 0.5
CLEARANCE_MM = 0.4
VIA_PAD_MM = 1.2
VIA_DRILL_MM = 0.6

# Motor-current-carrying nets get a wider trace than the generic
# TRACK_WIDTH_MM signal default - checked directly against pcbnew (see
# conversation): the whole board was a uniform 0.5mm, which a standard
# IPC-2221 external-layer/1oz-copper table puts at roughly 1A for a sane
# thermal rise, undersized for this design's measured 1.8A supply
# (current-limited, but "2 min continuous at half load" is a real,
# documented duty mode, not just brief pulses). 1.0mm covers 1.8A with
# ~5 C rise. At partial duty the motor loop could carry more than the
# supply current, but the firmware caps it (README 7.2); 1.3mm and
# 1.5mm left nets unroutable once vias kept 1mm from other pads.
# These have to be their own Specctra DSN class (pulled out
# of kicad_default's member list below), not just a bigger number
# patched into the global (width 500) after export - a uniform widen-
# in-place attempt broke clearance against neighbouring pads in the
# tightly-packed relay/diode cluster (K1/K2/D2), which was already
# routed right at the 0.4mm clearance limit at 0.5mm width. Freerouting
# needs the wider requirement as an actual per-net rule so it can find
# valid paths around that, not have it forced on afterward.
POWER_TRACK_WIDTH_MM = 1.0
# /SW: the buck's switch node carries the inductor current in fast edges;
# TI's layout guidance wants it short and wide.
POWER_NETS = ("VIN", "VSW", "/MRET", "MOT_1", "MOT_2", "/K2_COM", "/SW")
# A via in /SW is inductance in that loop: it is routed on F.Cu only.
SW_NODE_NETS = ("/SW",)
# These nets sit at up to 30V; a solder bridge at the 0.2mm signal
# clearance would put that on +5V and take out the ESP32, U2, U3 and U4.
# desk.kicad_pro's "Power" netclass (what DRC checks) is 0.5mm, the most
# the terminal blocks' own 0.54mm pin gap allows. The router keeps these
# tracks further out, so the routed gaps to logic copper come out wider.
POWER_CLEARANCE_MM = 0.5
# The buck output feeds the devkit, relays and logic (~0.5A) and was the
# signal default 0.3mm end to end; 0.8mm still enters the DIP pin rows.
SUPPLY_NETS = ("+5V", "/5V_BUCK")
SUPPLY_TRACK_WIDTH_MM = 0.8
# A 0.8/0.4mm signal via is marginal for 1.8A; power-net layer changes get
# their own larger padstack (0.6mm plated barrel, roughly 3A).
POWER_VIA_PAD_MM = 1.2
POWER_VIA_DRILL_MM = 0.6

ZONE_CLEARANCE_MM = 0.4
ZONE_THERMAL_GAP_MM = 0.3
STITCH_PITCH_MM = 5.0
# Vias keep this far from any other net's pad (desk.kicad_dru). Freerouting
# has no via-to-pin rule, so the DSN draws each via padstack inflated by
# the difference from its class clearance. KiCad's SES import keeps that
# inflated diameter (only the drill comes from the padstack name), so
# import_ses_and_zone() sets every via back to its real size.
VIA_TO_FOREIGN_PAD_MM = 1.0
# 29V copper keeps this far from a logic pad, and logic copper from a 29V
# pad (desk.kicad_dru). Freerouting has only class-pair clearances, which
# also hold wire to wire, so it routes to more than DRC asks.
POWER_TO_LOGIC_MM = 1.0
# A bridge from /WDOG or a gated output to an ungated drive line (GPIO side
# of U3) or a supply rail bypasses the watchdog, and LEDC PWM keeps running
# through a firmware hang (CLAUDE.md invariant 1). Keep the gated nets
# apart from both (desk.kicad_dru). Against every net, U3's pin rows
# become walls and the board doesn't route.
UNGATED_NETS = ("/KICK_IO", "/DIR_A_IO", "/DIR_B_IO", "/PWM_IO",
                "KICK", "DIR_A", "DIR_B", "PWM")
GATED_NETS = ("/WDOG", "Net-(Q3-G)", "Net-(Q4-G)", "Net-(R11-Pad1)")
GATE_BYPASS_MM = 0.5
# Q5's pads are narrowed to leave a 1mm gap; no foreign track may thread it.
FET_GATE_NETS = ("Net-(Q5-G)",)
FET_GATE_MM = 0.6
BOARD_MARGIN_MM = 2.0
# See the antenna keepout below.
ANTENNA_SIDE_STRIP_MM = 12.0

# MountingHole_* footprints (H1-H4) use a single NPTH pad (no copper
# annulus) with no keepout zone of their own - checked directly (see
# conversation): the GND pour was filling to within ~0.3mm of the drill
# edge, just the zone's own generic clearance setting, not a real
# mechanical keepout. A common M3 screw/washer head (~6mm) needs about
# 1.4mm past the 3.2mm drill edge to actually clear copper. This is a
# rule-area keepout (no copper fill, any layer), not just a wider
# clearance number, so it survives regardless of zone settings.
MOUNTING_HOLE_KEEPOUT_MM = 6.5


def _load_netclass(pro_path):
    """Take track/clearance/via sizes from the project's Default netclass,
    so the fab and milled boards each route to their own rules."""
    global TRACK_WIDTH_MM, CLEARANCE_MM, VIA_PAD_MM, VIA_DRILL_MM, ZONE_CLEARANCE_MM
    import json
    nc = json.load(open(pro_path))["net_settings"]["classes"][0]
    TRACK_WIDTH_MM = nc["track_width"]
    CLEARANCE_MM = ZONE_CLEARANCE_MM = nc["clearance"]
    VIA_PAD_MM, VIA_DRILL_MM = nc["via_diameter"], nc["via_drill"]


PRO_BACKUP = None


def run_py(code):
    """Run `code` as a standalone python3 subprocess and return stdout."""
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"subprocess failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout


def check_overlaps(src_path):
    # Courtyard-only, not full bounding box: silkscreen overlaps are expected
    # and accepted on this board - only a real F.Courtyard overlap indicates
    # parts that would physically collide. Polygon intersection, not
    # bounding boxes: U1's courtyard is U-shaped (the header strips and the
    # antenna end), since low parts sit under the raised devkit.
    out = run_py(f"""
import os, pcbnew
b = pcbnew.LoadBoard({src_path!r})
fps = list(b.GetFootprints())
polys = []
for fp in fps:
    fp.BuildCourtyardCaches()
    polys.append((fp.GetReference(), fp.GetCourtyard(pcbnew.F_CrtYd)))
overlaps = []
for i in range(len(polys)):
    for j in range(i + 1, len(polys)):
        inter = pcbnew.SHAPE_POLY_SET(polys[i][1])
        inter.BooleanIntersection(polys[j][1])
        if inter.Area() > 1e4:  # nm^2: ignore touching edges
            overlaps.append((polys[i][0], polys[j][0]))
print(overlaps, flush=True)
os._exit(0)
""")
    overlaps = ast.literal_eval(out.strip().splitlines()[-1])
    if overlaps:
        sys.exit(f"Footprint courtyard overlaps found, fix placement first: {overlaps}")


def strip_routing(src_path, dst_path):
    # Mounting-hole keepouts go in here, before the DSN export, so
    # Freerouting routes around them (added after routing, tracks ran
    # through them) and the GND pour fill later avoids them too.
    # Tracks and zones are stripped as text: pcbnew's Remove() on tracks
    # corrupts the heap in this build once anything else follows it.
    open(dst_path, "w").write(_strip_text(open(src_path).read()))
    run_py(f"""
import math, os
import pcbnew
b = pcbnew.LoadBoard({dst_path!r})
mounting_holes = [fp.GetPosition() for fp in b.GetFootprints()
                  if str(fp.GetFPID().GetLibItemName()).startswith("MountingHole")]
r = pcbnew.FromMM({MOUNTING_HOLE_KEEPOUT_MM} / 2)
for i, hpos in enumerate(mounting_holes):
    zone = pcbnew.ZONE(b)
    layers = pcbnew.LSET()
    layers.AddLayer(pcbnew.F_Cu)
    layers.AddLayer(pcbnew.B_Cu)
    zone.SetLayerSet(layers)
    zone.SetIsRuleArea(True)
    zone.SetDoNotAllowZoneFills(True)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)  # else it flags the mounting hole's own NPTH pad
    zone.SetZoneName(f"mounting_hole_keepout_{{i}}")
    outline = zone.Outline()
    outline.NewOutline()
    for seg in range(32):
        ang = 2 * math.pi * seg / 32
        outline.Append(int(hpos.x + r * math.cos(ang)), int(hpos.y + r * math.sin(ang)))
    b.Add(zone)

# The devkit footprint's antenna keepout covers only the module's own
# outline; past its tip the pour (and its stitching vias) would wrap the
# antenna in ground. Carry the same no-copper rule out to the nearest
# board edge, and inward over the first pin row, whose pins (3V3, GND) the
# devkit joins to their duplicates (the footprint's jumper pad groups).
edge = b.GetBoardEdgesBoundingBox()
for fp in b.GetFootprints():
    for kz in fp.Zones():
        if kz.GetZoneName() != "antenna_keepout":
            continue
        k = kz.GetBoundingBox()
        x0, y0, x1, y1 = k.GetLeft(), k.GetTop(), k.GetRight(), k.GetBottom()
        # Toward the edge the antenna points at (away from the pins), not
        # the nearest one: with the USB end at an edge, a side edge can be
        # nearer but runs along the antenna instead of past its tip.
        px = sum(pd.GetPosition().x for pd in fp.Pads()) / len(fp.Pads())
        py = sum(pd.GetPosition().y for pd in fp.Pads()) / len(fp.Pads())
        dx, dy = k.GetCenter().x - px, k.GetCenter().y - py
        if abs(dx) > abs(dy):
            side = "l" if dx < 0 else "r"
        else:
            side = "t" if dy < 0 else "b"
        if side == "l": x0 = edge.GetLeft()
        if side == "r": x1 = edge.GetRight()
        if side == "t": y0 = edge.GetTop()
        if side == "b": y1 = edge.GetBottom()
        # Inward, cover the pin row at the antenna end too, up to midway
        # to the next row: its pins need no copper (jumper pad groups).
        if side in "lr":
            cols = sorted(set(pd.GetPosition().x for pd in fp.Pads()),
                          key=lambda c: c if side == "l" else -c)
            mid = (cols[0] + cols[1]) // 2
            if side == "l": x1 = max(x1, mid)
            else: x0 = min(x0, mid)
        else:
            rows = sorted(set(pd.GetPosition().y for pd in fp.Pads()),
                          key=lambda c: c if side == "t" else -c)
            mid = (rows[0] + rows[1]) // 2
            if side == "t": y1 = max(y1, mid)
            else: y0 = min(y0, mid)
        # Sideways, a strip of pour narrower than this between the antenna
        # and a board edge is just a ground arm alongside it: clear it too.
        side_mm = pcbnew.FromMM({ANTENNA_SIDE_STRIP_MM})
        if side in "lr":
            if y0 - edge.GetTop() < side_mm: y0 = edge.GetTop()
            if edge.GetBottom() - y1 < side_mm: y1 = edge.GetBottom()
        else:
            if x0 - edge.GetLeft() < side_mm: x0 = edge.GetLeft()
            if edge.GetRight() - x1 < side_mm: x1 = edge.GetRight()
        zone = pcbnew.ZONE(b)
        layers = pcbnew.LSET()
        layers.AddLayer(pcbnew.F_Cu)
        layers.AddLayer(pcbnew.B_Cu)
        zone.SetLayerSet(layers)
        zone.SetIsRuleArea(True)
        zone.SetDoNotAllowZoneFills(True)
        zone.SetDoNotAllowTracks(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowPads(False)
        zone.SetZoneName("antenna_keepout_to_edge")
        outline = zone.Outline()
        outline.NewOutline()
        for px, py in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            outline.Append(int(px), int(py))
        b.Add(zone)

b.Save({dst_path!r})
os._exit(0)
""")


def _strip_text(txt):
    """Drop every top-level segment/via/arc/zone block from .kicad_pcb text."""
    out, i = [], 0
    pat = re.compile(r"\n\t\((segment|via|arc|zone)\b")
    while True:
        m = pat.search(txt, i)
        if not m:
            out.append(txt[i:])
            return "".join(out)
        out.append(txt[i:m.start()])
        j = _find_matching_paren(txt, m.start() + 2)
        i = j


def board_outline_mm(src_path):
    out = run_py(f"""
import pcbnew
b = pcbnew.LoadBoard({src_path!r})
edges = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
minx = min(pcbnew.ToMM(d.GetBoundingBox().GetLeft()) for d in edges)
miny = min(pcbnew.ToMM(d.GetBoundingBox().GetTop()) for d in edges)
maxx = max(pcbnew.ToMM(d.GetBoundingBox().GetRight()) for d in edges)
maxy = max(pcbnew.ToMM(d.GetBoundingBox().GetBottom()) for d in edges)
print(minx, miny, maxx, maxy)
""")
    return tuple(float(v) for v in out.strip().splitlines()[-1].split())


def jumper_pad_groups(pcb_text):
    """{ref: [pad numbers in any jumper pad group]}, from the board text
    (pcbnew's Python bindings don't expose the groups usably)."""
    groups = {}
    for m in re.finditer(r"\n\t\(footprint ", pcb_text):
        block = pcb_text[m.start() + 2:_find_matching_paren(pcb_text, m.start() + 2)]
        g = re.search(r"\(jumper_pad_groups\b", block)
        ref = re.search(r'\(property "Reference" "([^"]+)"', block)
        if g and ref:
            gblock = block[g.start():_find_matching_paren(block, g.start())]
            groups[ref.group(1)] = re.findall(r'"([^"]+)"', gblock)
    return groups


def export_and_patch_dsn(src_path, dsn_path):
    groups = jumper_pad_groups(open(src_path).read())
    run_py(f"""
import pcbnew
b = pcbnew.LoadBoard({src_path!r})
# A grouped pad under a no-tracks keepout is joined inside the part (the
# devkit's pins 1 and 44): routing it can only fail, so Freerouting doesn't
# see its net. This board copy is never saved; DRC counts the group.
keepouts = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
for ref, nums in {groups!r}.items():
    for pad in b.FindFootprintByReference(ref).Pads():
        if pad.GetNumber() in nums and any(
                z.Outline().Contains(pad.GetPosition()) for z in keepouts):
            pad.SetNetCode(0)
ok = pcbnew.ExportSpecctraDSN(b, {dsn_path!r})
assert ok, "ExportSpecctraDSN failed"
""")
    content = open(dsn_path).read()
    m = re.search(r"Via\[0-1\]_(\d+):(\d+)_um", content)
    if not m:
        sys.exit("could not find via padstack in exported DSN")
    old_dia = m.group(1)
    via_pad_um = int(VIA_PAD_MM * 1000)
    via_drill_um = int(VIA_DRILL_MM * 1000)
    content = content.replace(m.group(0), f"Via[0-1]_{via_pad_um}:{via_drill_um}_um")
    routed_um = _routed_via_um(VIA_PAD_MM, CLEARANCE_MM)
    content = content.replace(f"(circle F.Cu {old_dia})", f"(circle F.Cu {routed_um})")
    content = content.replace(f"(circle B.Cu {old_dia})", f"(circle B.Cu {routed_um})")
    content = content.replace("(width 200)", f"(width {int(TRACK_WIDTH_MM * 1000)})")
    content = content.replace("(clearance 200)", f"(clearance {int(CLEARANCE_MM * 1000)})")
    content = _add_power_via(content, f"Via[0-1]_{via_pad_um}:{via_drill_um}_um")
    content = _split_class(content, "power_nets",
                           tuple(n for n in POWER_NETS if n not in SW_NODE_NETS),
                           POWER_TRACK_WIDTH_MM, POWER_CLEARANCE_MM, via=_power_via_name())
    content = _split_class(content, "sw_node", SW_NODE_NETS, POWER_TRACK_WIDTH_MM,
                           POWER_CLEARANCE_MM, via=_power_via_name(), layer="F.Cu")
    content = _split_class(content, "supply_nets", SUPPLY_NETS, SUPPLY_TRACK_WIDTH_MM,
                           CLEARANCE_MM)
    # GND is exempt from POWER_TO_LOGIC_MM, so it needs a class of its own.
    content = _split_class(content, "gnd_net", ("GND",), TRACK_WIDTH_MM, CLEARANCE_MM)
    content = _split_class(content, "ungated", UNGATED_NETS, TRACK_WIDTH_MM, CLEARANCE_MM)
    content = _split_class(content, "gated", GATED_NETS, TRACK_WIDTH_MM, CLEARANCE_MM)
    content = _split_class(content, "fet_gate", FET_GATE_NETS, TRACK_WIDTH_MM, CLEARANCE_MM)
    content = _split_class(content, "rail_3v3", ("+3V3",), TRACK_WIDTH_MM, CLEARANCE_MM)
    logic = ("kicad_default", "supply_nets", "rail_3v3", "ungated", "gated", "fet_gate")
    content = _add_class_clearance(content, "power_nets", logic, POWER_TO_LOGIC_MM)
    content = _add_class_clearance(content, "sw_node", logic, POWER_TO_LOGIC_MM)
    content = _add_class_clearance(content, "gated",
                                   ("supply_nets", "rail_3v3", "ungated"),
                                   GATE_BYPASS_MM)
    content = _add_class_clearance(content, "fet_gate",
                                   ("kicad_default", "supply_nets", "rail_3v3", "gnd_net",
                                    "ungated", "gated"),
                                   FET_GATE_MM)
    open(dsn_path, "w").write(content)


def _add_class_clearance(content, cls, others, clearance_mm):
    """Freerouting's class-pair clearance: wires and pins of `cls` keep
    `clearance_mm` from those of each class in `others`. Goes last inside
    the (network ...) block, after the classes it names."""
    start = content.find("(network")
    if start == -1:
        sys.exit("could not find network block in exported DSN")
    end = _find_matching_paren(content, start)
    rules = "".join(
        f"\n    (class_class (classes {cls} {o})\n"
        f"      (rule (clearance {int(clearance_mm * 1000)}))\n    )"
        for o in others)
    return content[:end - 1] + rules + "\n  " + content[end - 1:]



def _dsn_token(net):
    # Specctra DSN quotes any net name containing characters that aren't
    # plain identifier chars (Kicad's own exporter already does this for
    # the member lists being patched here - matched, not reinvented).
    return f'"{net}"' if re.search(r"[^A-Za-z0-9_+/-]", net) else net


def _find_matching_paren(content, open_pos):
    """content[open_pos] must be '(' - return the index just past its
    matching ')'."""
    depth = 0
    for i in range(open_pos, len(content)):
        if content[i] == "(":
            depth += 1
        elif content[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    sys.exit("unbalanced parens scanning DSN class block")


# Freerouting places vias a little closer than the inflated padstack
# implies (0.978mm against U5's GND pad, diagonally), so inflate by this much more.
VIA_INFLATE_MARGIN_MM = 0.1


def _routed_via_um(pad_mm, clearance_mm):
    extra = max(0.0, VIA_TO_FOREIGN_PAD_MM - clearance_mm)
    if extra:
        extra += VIA_INFLATE_MARGIN_MM
    return int((pad_mm + 2 * extra) * 1000)


def _power_via_name():
    return f"Via[0-1]_{int(POWER_VIA_PAD_MM * 1000)}:{int(POWER_VIA_DRILL_MM * 1000)}_um"


def _add_power_via(content, signal_via):
    """Define the power-net via padstack and offer it to the router
    alongside the signal via; KiCad's SES import takes the drill from the
    padstack name."""
    name = _power_via_name()
    pad_um = _routed_via_um(POWER_VIA_PAD_MM, POWER_CLEARANCE_MM)
    content = content.replace(f'(via "{signal_via}")', f'(via "{signal_via}" "{name}")', 1)
    i = content.find(f'(padstack "{signal_via}"')
    if i == -1:
        sys.exit("could not find signal via padstack in exported DSN")
    return content[:i] + (
        f'(padstack "{name}"\n'
        f"      (shape (circle F.Cu {pad_um}))\n"
        f"      (shape (circle B.Cu {pad_um}))\n"
        f"      (attach off)\n"
        f"    )\n    ") + content[i:]


def _split_class(content, name, nets, width_mm, clearance_mm, via=None, layer=None):
    # Pull `nets` out of kicad_default's member list into their own class
    # with its own (rule (width ...)) - a class-level rule is what
    # Freerouting actually routes to; patching the global width after
    # export (like the plain TRACK_WIDTH_MM case above) can't give some
    # nets a different width than others.
    start = content.find("(class kicad_default")
    if start == -1:
        sys.exit("could not find kicad_default class in exported DSN")
    end = _find_matching_paren(content, start)
    block = content[start:end]

    members_m = re.search(r"\(class kicad_default((?:.|\n)*?)\(circuit", block)
    members = members_m.group(1)
    trimmed = members
    for net in nets:
        token = _dsn_token(net)
        trimmed, n = re.subn(r"\s+" + re.escape(token) + r"(?=\s)", "", trimmed,
                              count=1)
        if not n:
            sys.exit(f"net {net!r} not found in kicad_default class - "
                      f"check it's actually present on this board")
    block = block.replace(f"(class kicad_default{members}(circuit",
                          f"(class kicad_default{trimmed}(circuit", 1)

    uses = (f'        (use_via "{via}")\n' if via else "") + \
        (f"        (use_layer {layer})\n" if layer else "")
    circuit = f"      (circuit\n{uses}      )\n" if uses else ""
    new_class = (
        f"\n    (class {name} {' '.join(_dsn_token(n) for n in nets)}\n"
        f"{circuit}"
        f"      (rule\n"
        f"        (width {int(width_mm * 1000)})\n"
        f"        (clearance {int(clearance_mm * 1000)})\n"
        f"      )\n"
        f"    )"
    )
    # Insert the new class right after kicad_default's own closing paren -
    # still inside the enclosing (network ...) block, as a sibling class,
    # not after it (that would be a syntax error Freerouting can't parse).
    return content[:start] + block + new_class + content[end:]


def run_freerouting(dsn_path, ses_path, passes, allow_unrouted=False):
    if not os.path.exists(FREEROUTING_JAR):
        sys.exit(f"Freerouting jar not found at {FREEROUTING_JAR}")
    result = subprocess.run(
        [
            "java", "-Djava.awt.headless=true", "-jar", FREEROUTING_JAR,
            "-de", dsn_path, "-do", ses_path, "-mp", str(passes),
            # Fanout drops a via beside every SMD pin (U5) before routing;
            # without it U5's tracks stay on F.Cu.
            "--router.fanout.enabled=false",
        ],
        capture_output=True, text=True, timeout=300,
    )
    log = result.stdout + result.stderr
    print(log[-1500:])
    # Unrouted only: Freerouting's class-pair clearance (POWER_TO_LOGIC_MM)
    # also counts pin to pin inside one footprint (Q5's gate beside its
    # drain), which no route can fix and DRC's rule exempts. DRC judges
    # clearance instead.
    m = re.findall(r"(\d+) unrouted and (\d+) violations", log)
    if not m or m[-1][0] != "0":
        if not allow_unrouted:
            sys.exit("Freerouting did not fully complete - see log above "
                     "(--allow-unrouted saves the partial result, for DRC to name what is left)")
        print("WARNING: saving a partial route")


def import_ses_and_zone(clean_path, ses_path, out_path):
    out = run_py(f"""
import pcbnew

b = pcbnew.LoadBoard({clean_path!r})
ok = pcbnew.ImportSpecctraSES(b, {ses_path!r})
assert ok, "ImportSpecctraSES failed"
# The DSN padstacks are inflated (VIA_TO_FOREIGN_PAD_MM) and the import
# keeps that diameter: set each via back to its class's real size.
power_nets = {POWER_NETS!r}
for t in b.Tracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        pw = t.GetNetname() in power_nets
        t.SetWidth(pcbnew.FromMM({POWER_VIA_PAD_MM} if pw else {VIA_PAD_MM}))
        t.SetDrill(pcbnew.FromMM({POWER_VIA_DRILL_MM} if pw else {VIA_DRILL_MM}))
print("via sizes", sorted({{(pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)), pcbnew.ToMM(t.GetDrill()))
                            for t in b.Tracks() if t.Type() == pcbnew.PCB_VIA_T}}))

# Freerouting's own SMD-pin fanout stage (escaping a surface-mount pad
# onto the routing grid) doesn't reliably respect the DSN width rule -
# checked directly (see conversation, U1's TO-263-5 swap): 3 short stub
# segments came back at 0.375mm against this board's 0.5mm netclass
# floor. Width is a floor-only fix (never narrows a wider, intentional
# power-net segment - see POWER_TRACK_WIDTH_MM above - only ever raises
# a too-thin one up to the base minimum).
min_width = pcbnew.FromMM({TRACK_WIDTH_MM})
widened = 0
for t in b.Tracks():
    if t.Type() == pcbnew.PCB_TRACE_T and t.GetWidth() < min_width:
        t.SetWidth(min_width)
        widened += 1
if widened:
    print(f"widened {{widened}} undersized fanout stub(s) to {TRACK_WIDTH_MM}mm")

# Same fanout stage sometimes leaves a via that only ever touches copper
# (track or filled zone) on ONE of its two spanned layers - provably not
# completing a layer transition (also checked directly: one such via
# had 2 F.Cu tracks and zero B.Cu tracks). Safe to remove: if it were
# carrying the net across layers, the other layer would show it.
def _touches_layer(b, pos, net, layer_name):
    for t in b.Tracks():
        if (t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() == net
                and t.GetLayerName() == layer_name
                and (min((t.GetStart() - pos).EuclideanNorm(),
                         (t.GetEnd() - pos).EuclideanNorm()) < 1000)):
            return True
    layer_id = pcbnew.F_Cu if layer_name == "F.Cu" else pcbnew.B_Cu
    for zone in b.Zones():
        if (not zone.GetIsRuleArea() and zone.IsOnLayer(layer_id)
                and zone.GetNetname() == net
                and zone.HitTestFilledArea(layer_id, pos)):
            return True
    for fp in b.GetFootprints():
        for pad in fp.Pads():
            if (pad.GetNetname() == net
                    and layer_id in pad.GetLayerSet().Seq()
                    and (pad.GetPosition() - pos).EuclideanNorm() < 1000):
                return True
    return False

# Freerouting sometimes leaves a zero-length segment behind.
stubs = [t for t in list(b.Tracks()) if t.Type() == pcbnew.PCB_TRACE_T
         and t.GetStart() == t.GetEnd()]
for t in stubs:
    b.Remove(t)

dangling = [v for v in list(b.Tracks()) if v.Type() == pcbnew.PCB_VIA_T
            and not (_touches_layer(b, v.GetPosition(), v.GetNetname(), "F.Cu")
                     and _touches_layer(b, v.GetPosition(), v.GetNetname(), "B.Cu"))]
for v in dangling:
    b.Remove(v)
if dangling:
    print(f"removed {{len(dangling)}} dangling via(s) touching only one copper layer")

b.Save({out_path!r})
n_tracks = sum(1 for t in b.Tracks() if t.Type() == pcbnew.PCB_TRACE_T)
n_vias = sum(1 for t in b.Tracks() if t.Type() == pcbnew.PCB_VIA_T)
print(n_tracks, n_vias)
""")
    # last "N M" line: swig leak warnings can follow it on stdout
    n_tracks, n_vias = [l for l in out.splitlines() if re.fullmatch(r"\d+ \d+", l.strip())][-1].split()
    print(f"Routed: {{n_tracks}} tracks, {{n_vias}} vias".format(n_tracks=n_tracks, n_vias=n_vias))

    # The Save() above wrote a default project over PRO_PATH. Put the real
    # one back before the pour is filled, or it fills at the default
    # clearance right up against the Power netclass's nets.
    if PRO_BACKUP:
        shutil.copy2(PRO_BACKUP, PRO_PATH)

    minx, miny, maxx, maxy = board_outline_mm(out_path)
    m = BOARD_MARGIN_MM
    x0, y0, x1, y1 = minx + m, miny + m, maxx - m, maxy - m

    out = run_py(f"""
import pcbnew
import math
b = pcbnew.LoadBoard({out_path!r})

for layer, name in [(pcbnew.F_Cu, "GND_POUR"), (pcbnew.B_Cu, "GND_POUR_B")]:
    zone = pcbnew.ZONE(b)
    zone.SetLayer(layer)
    zone.SetNetCode(b.GetNetcodeFromNetname("GND"))
    zone.SetZoneName(name)
    outline = zone.Outline()
    outline.NewOutline()
    for px, py in [({x0}, {y0}), ({x1}, {y0}), ({x1}, {y1}), ({x0}, {y1})]:
        outline.Append(int(pcbnew.FromMM(px)), int(pcbnew.FromMM(py)))
    zone.SetIsFilled(False)
    zone.SetLocalClearance(pcbnew.FromMM({ZONE_CLEARANCE_MM}))
    zone.SetThermalReliefGap(pcbnew.FromMM({ZONE_THERMAL_GAP_MM}))
    # Remove disconnected fill fragments. On the milling pipeline this was
    # deliberately NEVER (cheaper to mill solid copper than carve bare
    # board out of the same area) - that argument doesn't apply to a
    # fab-etched board, where isolated GND-labelled copper that isn't
    # actually connected to GND serves no purpose and is just left removed.
    zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(zone)

filler = pcbnew.ZONE_FILLER(b)
filler.Fill(b.Zones())

# Stitch the two GND pours on a grid wherever both layers are GND fill all
# the way round the via (the fill already keeps clear of other nets, so
# that is a clearance check). Without this the pours joined only through
# through-hole pads, and U5's SMD ground pins sat on F.Cu only.
gnd = b.GetNetcodeFromNetname("GND")
pad_r = pcbnew.FromMM({VIA_PAD_MM}) / 2 + pcbnew.FromMM(0.15)
step = pcbnew.FromMM({STITCH_PITCH_MM})
zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetCode() == gnd]
holes = [(pd.GetPosition(), max(pd.GetDrillSize().x, pd.GetDrillSize().y) / 2)
         for fp in b.GetFootprints() for pd in fp.Pads() if pd.GetDrillSize().x > 0]
holes += [(t.GetPosition(), t.GetDrill() / 2) for t in b.Tracks() if t.Type() == pcbnew.PCB_VIA_T]
via_hole_r = pcbnew.FromMM({VIA_DRILL_MM}) / 2
def clear_of_holes(x, y):
    # hole-to-hole spacing (fill clearance only covers copper)
    return all(((hp.x - x) ** 2 + (hp.y - y) ** 2) ** 0.5 > hr + via_hole_r + pcbnew.FromMM(0.5)
               for hp, hr in holes)
# Not inside a pad either: an SMD pad's mask opening (U5's tab) leaves the
# via untented, and it wicks the solder away when the part is fitted. And
# 1mm clear of any other net's pad (desk.kicad_dru): a generous hand-
# soldered joint can reach a via whose tent failed.
pads = [pd for fp in b.GetFootprints() for pd in fp.Pads()]
# +0.05: HitTest measured a via 0.997mm from a round pad as clear.
foreign_r = pcbnew.FromMM({VIA_PAD_MM}) / 2 + pcbnew.FromMM(1.05)
def clear_of_pads(x, y):
    p = pcbnew.VECTOR2I(int(x), int(y))
    return not any(pd.HitTest(p, int(pad_r if pd.GetNetCode() == gnd else foreign_r))
                   for pd in pads)
def all_gnd(x, y):
    for dx, dy in ((0, 0), (pad_r, 0), (-pad_r, 0), (0, pad_r), (0, -pad_r),
                   (pad_r * 0.7, pad_r * 0.7), (-pad_r * 0.7, pad_r * 0.7),
                   (pad_r * 0.7, -pad_r * 0.7), (-pad_r * 0.7, -pad_r * 0.7)):
        p = pcbnew.VECTOR2I(int(x + dx), int(y + dy))
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not any(z.IsOnLayer(layer) and z.HitTestFilledArea(layer, p) for z in zones):
                return False
    return True
n = 0
x = pcbnew.FromMM({x0}) + step / 2
while x < pcbnew.FromMM({x1}):
    y = pcbnew.FromMM({y0}) + step / 2
    while y < pcbnew.FromMM({y1}):
        if clear_of_holes(x, y) and clear_of_pads(x, y) and all_gnd(x, y):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
            v.SetWidth(pcbnew.FromMM({VIA_PAD_MM}))
            v.SetDrill(pcbnew.FromMM({VIA_DRILL_MM}))
            v.SetNetCode(gnd)
            b.Add(v)
            n += 1
        y += step
    x += step
print(f"{{n}} GND stitching vias")
filler.Fill(b.Zones())
b.Save({out_path!r})
""")
    print(next((l for l in out.splitlines() if "stitching" in l), ""))


def main():
    global PCB_PATH, PRO_PATH, PRO_BACKUP
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=10, help="Freerouting max passes")
    ap.add_argument("--allow-unrouted", action="store_true",
                    help="save even if Freerouting leaves nets unrouted")
    ap.add_argument("--pcb", default=PCB_PATH, help="board to re-route (default: ../desk.kicad_pcb)")
    args = ap.parse_args()
    PCB_PATH = os.path.abspath(args.pcb)
    PRO_PATH = os.path.splitext(PCB_PATH)[0] + ".kicad_pro"
    _load_netclass(PRO_PATH)

    pro_backup = None
    if os.path.exists(PRO_PATH):
        pro_backup = PRO_PATH + ".reroute-backup"
        shutil.copy2(PRO_PATH, pro_backup)
    PRO_BACKUP = pro_backup

    try:
        with tempfile.TemporaryDirectory() as tmp:
            check_overlaps(PCB_PATH)

            clean_path = os.path.join(tmp, "clean.kicad_pcb")
            strip_routing(PCB_PATH, clean_path)

            print(f"Routing {board_outline_mm(clean_path)} board...")

            dsn_path = os.path.join(tmp, "route.dsn")
            ses_path = os.path.join(tmp, "route.ses")
            export_and_patch_dsn(clean_path, dsn_path)

            run_freerouting(dsn_path, ses_path, args.passes, args.allow_unrouted)

            import_ses_and_zone(clean_path, ses_path, PCB_PATH)
            print(f"Saved {PCB_PATH}")
    finally:
        if pro_backup:
            shutil.move(pro_backup, PRO_PATH)
            print(f"Restored {PRO_PATH} (pcbnew's Save() calls can clobber it - see comment at top)")

    print("Run `kicad-cli pcb drc --severity-all desk.kicad_pcb` from schematics/ to verify.")


if __name__ == "__main__":
    main()
