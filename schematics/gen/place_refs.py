#!/usr/bin/env python3
"""Place every footprint's silkscreen reference where it is readable.

Also labels each terminal block with its pins, and adds a revision mark.

Tries positions around each part (above, below, then beside it rotated,
then anywhere near it) and takes the first that stays on the board, clear
of pads, silkscreen lines and references already placed, off the part's
own body (hidden once fitted) and nearer this part than any other. Mounting
hole references are hidden: they say nothing useful and sat off the board.
Run after reroute_pcb.py, so the stitching vias it adds are avoided too.

Usage (from schematics/gen/): python3 place_refs.py ../desk.kicad_pcb
"""
import os
import shutil
import sys

import pcbnew
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

GAP = 0.15         # text to silk / text to text, mm
PAD_GAP = 0.25     # text to pad edge (mask opening plus margin), mm
OWNER_MARGIN = 0.5  # a reference sits this much nearer its own part than any other, mm
EDGE_GAP = 0.5     # text to board edge, mm
SIZES = (1.0,)       # JLCPCB's minimum text height
STROKE = 0.16        # just over JLCPCB's 0.153mm minimum line width
# Bidirectional TVS on a diode footprint: its cathode "K" would mislead.
NO_POLARITY = ("D4", "D9")
# No spot beside it reads as its own (the one to its right reads as L1's),
# and a relay can't be mistaken for anything else once fitted: its
# reference goes on its body, readable at assembly.
ON_BODY = ("K2",)
REVISION = "desk-retrofit rev 2"
LABELS = {"TB5": "supply", "TB4": "motor", "TB2": "handset power",
          "TB6": "ToF power", "TB3": "ToF bus", "TB1": "handset rockers"}
PIN_LABELS = ("J5",)
LABEL_NETS = {"VIN": "+29V", "+3V3": "3V3", "+5V": "5V", "MOT_1": "M1", "MOT_2": "M2",
              "/SDA": "SDA", "/SCL": "SCL", "HND_A": "HA", "HND_B": "HB"}


def mm(v):
    return pcbnew.ToMM(v)


def xy(p):
    return (mm(p.x), mm(p.y))


def bbox_geom(bb):
    return box(mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom()))


def silk_geom(g):
    w = mm(g.GetWidth()) / 2 + GAP
    shape = g.GetShape()
    if shape == pcbnew.SHAPE_T_SEGMENT:
        return LineString([xy(g.GetStart()), xy(g.GetEnd())]).buffer(w)
    if shape == pcbnew.SHAPE_T_RECTANGLE:
        return bbox_geom(g.GetBoundingBox()).exterior.buffer(w)
    if shape == pcbnew.SHAPE_T_CIRCLE:
        c, r = Point(xy(g.GetCenter())), mm(g.GetRadius())
        return c.buffer(r + w).difference(c.buffer(max(r - w, 0)))
    if shape == pcbnew.SHAPE_T_ARC:
        return LineString([xy(g.GetStart()), xy(g.GetArcMid()), xy(g.GetEnd())]).buffer(w)
    if shape == pcbnew.SHAPE_T_POLY:
        return bbox_geom(g.GetBoundingBox()).buffer(GAP)
    return bbox_geom(g.GetBoundingBox()).buffer(GAP)


def main():
    pcb = os.path.abspath(sys.argv[1])
    pro = os.path.splitext(pcb)[0] + ".kicad_pro"
    shutil.copy2(pro, pro + ".refs-backup")  # Save() can clobber it, see reroute_pcb.py
    try:
        b = pcbnew.LoadBoard(pcb)
        # Board-level texts are regenerated on every run. Delete(), not
        # Remove(): after Remove() this pcbnew build's SWIG wrappers return
        # raw pointers (BOX2I and the like) for the rest of the run.
        for d in [d for d in b.GetDrawings() if d.GetClass() == "PCB_TEXT"
                  and d.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)]:
            b.Delete(d)
        edge = bbox_geom(b.GetBoardEdgesBoundingBox()).buffer(-EDGE_GAP)
        fps = list(b.GetFootprints())

        blocked = []
        pad_nets = {}  # ref -> [(x, net)]; fp.Pads() isn't reliably iterable twice
        pad_rows = {}  # ref -> [(y, net)]
        for fp in fps:
            if str(fp.GetFPID().GetLibItemName()).startswith("MountingHole"):
                fp.Reference().SetVisible(False)
                # Keep text clear of the screw head, not just the drill.
                blocked.append(Point(xy(fp.GetPosition())).buffer(3.3))
            for pad in fp.Pads():
                blocked.append(bbox_geom(pad.GetBoundingBox()).buffer(PAD_GAP))
                pad_nets.setdefault(fp.GetReference(), []).append(
                    (pad.GetPosition().x, pad.GetNetname()))
                pad_rows.setdefault(fp.GetReference(), []).append(
                    (pad.GetPosition().y, pad.GetNetname()))
            for g in fp.GraphicalItems():
                if g.GetLayer() != pcbnew.F_SilkS:
                    continue
                if (fp.GetReference() in NO_POLARITY and g.GetClass() != "PCB_SHAPE"
                        and g.GetText() == "K"):
                    # To the fab layer: SetVisible(False) on footprint text
                    # does not survive Save() in this pcbnew build.
                    g.SetLayer(pcbnew.F_Fab)
                    continue
                if g.GetClass() == "PCB_SHAPE":
                    blocked.append(silk_geom(g))
                elif g.IsVisible():  # e.g. the diode footprints' "K" marker
                    blocked.append(bbox_geom(g.GetBoundingBox()).buffer(GAP))
        fixed = unary_union(blocked)
        # Silk over a via prints broken (clipped at the hole). Pure GND
        # stitching vias (no track ends on them) can make way for a
        # terminal label, though: one of ~80 is worth less than a label
        # saying which block carries 29V.
        ends = {(t.GetStart().x, t.GetStart().y) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"}
        ends |= {(t.GetEnd().x, t.GetEnd().y) for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"}
        stitches = []
        for t in b.GetTracks():
            if t.GetClass() == "PCB_VIA":
                g = Point(xy(t.GetPosition())).buffer(mm(t.GetWidth(pcbnew.F_Cu)) / 2 + PAD_GAP)
                blocked.append(g)
                if t.GetNetname() == "GND" and (t.GetPosition().x, t.GetPosition().y) not in ends:
                    stitches.append((t, g))
                else:
                    fixed = fixed.union(g)
        obstacles = unary_union(blocked)

        # Big parts first: they have the fewest good spots.
        def area(fp):
            bb = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            return bb.GetWidth() * bb.GetHeight()

        court = {}
        for fp in fps:
            fp.BuildCourtyardCaches()
            ps = fp.GetCourtyard(pcbnew.F_CrtYd)
            if ps.OutlineCount():
                o = ps.Outline(0)
                court[fp.GetReference()] = Polygon(
                    [xy(o.CPoint(i)) for i in range(o.PointCount())]).buffer(0)
        placed = []
        # The devkit's courtyard box overhangs its outline (the antenna stub
        # sticks out on one side only), so a spot "beside the box" can float
        # millimetres from the module. Its reference must hug the outline.
        u1 = next(fp for fp in fps if fp.GetReference() == "U1")
        u1_silk = unary_union([silk_geom(g) for g in u1.GraphicalItems()
                               if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == "PCB_SHAPE"])

        owner_margin = [OWNER_MARGIN]  # dropped to 0 for a part that fits nowhere

        def fits(item, own_ref, body, under_ok, obs):
            g = bbox_geom(item.GetBoundingBox())
            if not edge.contains(g) or g.intersects(obs):
                return False
            if any(g.intersects(p) for p in placed):
                return False
            if own_ref is None:
                return True
            if not under_ok and g.intersects(body):
                return False
            if own_ref == "U1" and g.distance(u1_silk) > 0.6:
                return False
            # Must read as this part's, not a neighbour's: clearly nearer
            # its own body. A tie (a reference midway between two identical
            # resistors) reads either way, and a swapped 1k/10k there
            # silently disables a drive line.
            own = g.distance(court[own_ref])
            margin = owner_margin[0] if item.GetClass() == "PCB_FIELD" else 0.0
            return not any(g.distance(c) < own + margin
                           for k, c in court.items() if k != own_ref)

        def put(item, fp, cands_for, obs=None, unders=None):
            """Try `cands_for(size)` positions at each text size; keep the
            first that fits. Outside the part first: text under the body is
            gone once the part is fitted, so under it only as a last resort."""
            own_ref = fp.GetReference() if fp else None
            body = None
            if fp:
                cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
                # The devkit's courtyard is a U around the parts under it,
                # but its board covers the whole box.
                body = (bbox_geom(cy) if own_ref == "U1" else court[own_ref])
            for size in SIZES:
                item.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
                item.SetTextThickness(pcbnew.FromMM(STROKE))
                cands = cands_for(size)
                for under_ok in (unders or ((False, True) if fp else (False,))):
                    for x, y, ang in cands:
                        item.SetTextAngleDegrees(ang)
                        item.SetPosition(pcbnew.VECTOR2I_MM(x, y))
                        if fits(item, own_ref, body, under_ok,
                                obstacles if obs is None else obs):
                            placed.append(bbox_geom(item.GetBoundingBox()).buffer(GAP))
                            return True
            return False

        def around(fp):
            cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            l, t, r, bt = mm(cy.GetLeft()), mm(cy.GetTop()), mm(cy.GetRight()), mm(cy.GetBottom())
            cx, cyc = (l + r) / 2, (t + bt) / 2

            def cands_for(size):
                h = 0.85 * size + 0.25  # a text's box is ~1.7x its size tall
                cands = []
                for y in (t - h, bt + h):
                    cands += [(x, y, 0) for x in (cx, l + 2, r - 2, l, r)]
                for x in (l - h, r + h):
                    cands += [(x, y, 90) for y in (cyc, t + 2, bt - 2)]
                # Then anywhere near the part, closest to its centre first.
                grid = [(l - 3 + i * 0.5, t - 3 + j * 0.5, ang)
                        for i in range(int((r - l + 6) / 0.5) + 1)
                        for j in range(int((bt - t + 6) / 0.5) + 1) for ang in (0, 90)]
                return cands + sorted(grid, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cyc) ** 2)
            return cands_for

        def text(s, layer=pcbnew.F_SilkS):
            t = pcbnew.PCB_TEXT(b)
            t.SetText(s)
            t.SetLayer(layer)
            t.SetMirrored(layer == pcbnew.B_SilkS)
            b.Add(t)
            return t

        failed = []
        dropped = []

        def drop_under(area_, why):
            for v, g in list(stitches):
                if g.intersects(area_):
                    b.Delete(v)
                    stitches.remove((v, g))
                    dropped.append(why)
        byref = {fp.GetReference(): fp for fp in fps}
        # What each terminal block carries, before any reference claims the
        # space: six identical blocks, and 29V on the wrong one kills the
        # board. Pins in left-to-right order seen from the top.
        stacked = {}
        for ref, label in LABELS.items():
            fp = byref[ref]
            pins = sorted(pad_nets[ref])
            words = [LABEL_NETS.get(n, n) for _, n in pins]
            # Centred on its own pins, so each word sits over the pin it
            # names; never the free-roaming grid, which can drift over the
            # neighbouring block and read as its label.
            px = mm((pins[0][0] + pins[-1][0]) / 2)
            cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            t, bt = mm(cy.GetTop()), mm(cy.GetBottom())

            def label_cands(size, px=px, t=t, bt=bt):
                h = 0.85 * size + 0.3  # a text's box is ~1.7x its size tall
                return [(px + dx, y, 0) for y in (t - h, bt + h)
                        for dx in (0, -0.5, 0.5, -1.0, 1.0)]
            lbl = text(" ".join(words))
            if not put(lbl, fp, label_cands, obs=fixed):
                failed.append(f"{ref} label")
                continue
            drop_under(bbox_geom(lbl.GetBoundingBox()), ref)
            # The reference goes on the label's far side from the block,
            # centred like it, so the row reads block / pins / name.
            lb = lbl.GetBoundingBox()
            below = mm(lb.GetCenter().y) > mm(cy.GetCenter().y)
            ly = mm(lb.GetBottom()) if below else mm(lb.GetTop())

            def ref_cands(size, px=px, ly=ly, below=below):
                h = 0.85 * size + 0.3
                y = ly + h if below else ly - h
                return [(px + dx, y, 0) for dx in (0, -0.5, 0.5, -1.0, 1.0)]
            stacked[ref] = ref_cands
        # Pin headers (upright, pins top to bottom): each pin gets its own
        # label beside it, justified against the header, all on one side.
        for ref in PIN_LABELS:
            fp = byref[ref]
            cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            l, r = mm(cy.GetLeft()), mm(cy.GetRight())
            for side in (-1, 1):
                mark = len(placed)
                items = []
                for y, net in sorted(pad_rows[ref]):
                    lbl = text(LABEL_NETS.get(net, net).replace("GPIO", "IO"))
                    lbl.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_RIGHT if side < 0
                                        else pcbnew.GR_TEXT_H_ALIGN_LEFT)
                    items.append(lbl)
                    x = l - 0.2 if side < 0 else r + 0.2
                    if not put(lbl, fp, lambda size, x=x, y=mm(y): [(x, y, 0)],
                               obs=fixed, unders=(False,)):
                        break
                else:
                    for lbl in items:
                        drop_under(bbox_geom(lbl.GetBoundingBox()), ref)
                    break
                del placed[mark:]
                for lbl in items:
                    b.Delete(lbl)
            else:
                failed.append(f"{ref} pin labels")
        # Most constrained first: count each part's beside-the-body spots on
        # an empty board, so a part with few options picks before its
        # neighbours take them. Ties go to the bigger part.
        def options(fp):
            if not fp.Reference().IsVisible() or fp.GetReference() not in court:
                return 0
            own, body, ref = fp.GetReference(), court[fp.GetReference()], fp.Reference()
            n = 0
            for x, y, ang in around(fp)(SIZES[0])[:40]:
                ref.SetTextAngleDegrees(ang)
                ref.SetPosition(pcbnew.VECTOR2I_MM(x, y))
                g = bbox_geom(ref.GetBoundingBox())
                if edge.contains(g) and not g.intersects(fixed) and not g.intersects(body):
                    n += 1
            return n
        order = sorted(fps, key=lambda fp: (options(fp), -area(fp)))
        for fp in order:
            if not fp.Reference().IsVisible():
                continue
            # A reference may displace a stitching via rather than end up
            # under its part's body, hidden once fitted. Terminal block
            # references always may, so each lines up beside its block like
            # the rest of the row.
            ref = fp.GetReference()
            if ref in ON_BODY:
                if not put(fp.Reference(), fp, around(fp), unders=(True,)):
                    failed.append(ref)
                continue
            ok = False
            if ref in stacked and put(fp.Reference(), fp, stacked[ref], obs=fixed, unders=(False,)):
                ok = True
                drop_under(bbox_geom(fp.Reference().GetBoundingBox()), ref)
            ok = ok or (ref not in LABELS and put(fp.Reference(), fp, around(fp), unders=(False,)))
            if not ok and put(fp.Reference(), fp, around(fp), obs=fixed, unders=(False,)):
                ok = True
                drop_under(bbox_geom(fp.Reference().GetBoundingBox()), ref)
            if not ok and not put(fp.Reference(), fp, around(fp), unders=(True,)):
                # Crowded spots: plain "nearer its own part" beats text
                # left over a neighbour's silkscreen.
                owner_margin[0] = 0.0
                ok = put(fp.Reference(), fp, around(fp), unders=(False, True))
                owner_margin[0] = OWNER_MARGIN
                if ok:
                    print(f"{ref}: reference only marginally nearer its own part")
                if not ok:
                    failed.append(ref)
        # Revision mark, so this board can't be mistaken for revision 1. On
        # the back, which carries no other text: on the front, wherever it
        # fits it ends up beside some part's reference and reads as one.
        bb = b.GetBoardEdgesBoundingBox()
        bx, by = mm(bb.GetCenter().x), mm(bb.GetBottom())
        grid = [(mm(bb.GetLeft()) + i * 0.5, mm(bb.GetTop()) + j * 0.5, 0)
                for i in range(int(mm(bb.GetWidth()) / 0.5)) for j in range(int(mm(bb.GetHeight()) / 0.5))]
        grid.sort(key=lambda c: (c[0] - bx) ** 2 + (c[1] - by) ** 2)
        if not put(text(REVISION, pcbnew.B_SilkS), None, lambda size: grid):
            failed.append("revision mark")

        if dropped:
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
            print(f"dropped {len(dropped)} stitching via(s) for {sorted(set(dropped))}")
        b.Save(pcb)
        print(f"placed {len(placed)} texts" + (f"; no spot for {failed}" if failed else ""))
    finally:
        shutil.move(pro + ".refs-backup", pro)
    sys.stdout.flush()
    os._exit(0)  # pcbnew's teardown crashes in this build, see reroute_pcb.py


if __name__ == "__main__":
    main()
