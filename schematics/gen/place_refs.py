#!/usr/bin/env python3
"""Place every footprint's silkscreen reference where it is readable.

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
EDGE_GAP = 0.5     # text to board edge, mm
SIZES = (1.0, 0.8)  # preferred text height first; 0.8 only where 1.0 won't fit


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
        edge = bbox_geom(b.GetBoardEdgesBoundingBox()).buffer(-EDGE_GAP)
        fps = list(b.GetFootprints())

        blocked = []
        for fp in fps:
            if str(fp.GetFPID().GetLibItemName()).startswith("MountingHole"):
                fp.Reference().SetVisible(False)
                # Keep text clear of the screw head, not just the drill.
                blocked.append(Point(xy(fp.GetPosition())).buffer(3.3))
            for pad in fp.Pads():
                blocked.append(bbox_geom(pad.GetBoundingBox()).buffer(PAD_GAP))
            for g in fp.GraphicalItems():
                if g.GetLayer() != pcbnew.F_SilkS:
                    continue
                if g.GetClass() == "PCB_SHAPE":
                    blocked.append(silk_geom(g))
                elif g.IsVisible():  # e.g. the diode footprints' "K" marker
                    blocked.append(bbox_geom(g.GetBoundingBox()).buffer(GAP))
        # Silk over a via prints broken (clipped at the hole).
        for t in b.GetTracks():
            if isinstance(t, pcbnew.PCB_VIA):
                blocked.append(Point(xy(t.GetPosition())).buffer(mm(t.GetWidth(pcbnew.F_Cu)) / 2 + PAD_GAP))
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
        failed = []
        for fp in sorted(fps, key=area, reverse=True):
            ref = fp.Reference()
            if not ref.IsVisible():
                continue
            cy = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            l, t, r, bt = mm(cy.GetLeft()), mm(cy.GetTop()), mm(cy.GetRight()), mm(cy.GetBottom())
            cx, cyc = (l + r) / 2, (t + bt) / 2
            done = False
            # The devkit's courtyard is a U around the parts under it, but
            # its board covers the whole box.
            body = box(l, t, r, bt) if fp.GetReference() == "U1" else court[fp.GetReference()]
            for size in SIZES:
                ref.SetTextSize(pcbnew.VECTOR2I_MM(size, size))
                ref.SetTextThickness(pcbnew.FromMM(0.15 if size >= 1 else 0.12))
                h = size / 2 + 0.2
                cands = []
                for y in (t - h, bt + h):
                    cands += [(x, y, 0) for x in (cx, l + 2, r - 2, l, r)]
                for x in (l - h, r + h):
                    cands += [(x, y, 90) for y in (cyc, t + 2, bt - 2)]
                # Then anywhere near the part, closest to its centre first.
                grid = [(l - 3 + i * 0.5, t - 3 + j * 0.5, ang)
                        for i in range(int((r - l + 6) / 0.5) + 1)
                        for j in range(int((bt - t + 6) / 0.5) + 1) for ang in (0, 90)]
                cands += sorted(grid, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cyc) ** 2)
                # Outside the part first: a reference under the body is gone
                # once the part is fitted. Under it only if nothing else fits.
                for under_ok in (False, True):
                    for x, y, ang in cands:
                        ref.SetTextAngleDegrees(ang)
                        ref.SetPosition(pcbnew.VECTOR2I_MM(x, y))
                        g = bbox_geom(ref.GetBoundingBox())
                        if not edge.contains(g) or g.intersects(obstacles):
                            continue
                        if any(g.intersects(p) for p in placed):
                            continue
                        if not under_ok and g.intersects(body):
                            continue
                        # Must read as this part's, not a neighbour's.
                        own = g.distance(court[fp.GetReference()])
                        if any(g.distance(c) < own for k, c in court.items()
                               if k != fp.GetReference()):
                            continue
                        placed.append(g.buffer(GAP))
                        done = True
                        break
                    if done:
                        break
                if done:
                    break
            if not done:
                failed.append(fp.GetReference())
        b.Save(pcb)
        print(f"placed {len(placed)} references" + (f"; no spot for {failed}" if failed else ""))
    finally:
        shutil.move(pro + ".refs-backup", pro)
    sys.stdout.flush()
    os._exit(0)  # pcbnew's teardown crashes in this build, see reroute_pcb.py


if __name__ == "__main__":
    main()
