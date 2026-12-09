#!/usr/bin/env python3
"""Detect text that collides with a line or with other text - purely
cosmetic, but it makes the sheet hard to read.

Works on the exported SVG, not the generator: KiCad draws every string as
its own `stroked-text` group, so each text's real rendered extent is known
exactly, after field rotation and justification. Every other path is
drawing (wires, symbol bodies, pins). Each text box is shrunk by TOL so
text that merely sits close to a line, like a label on its wire, passes.

Usage: python3 find_text_overlaps.py [../desk.svg]
"""
import re
import sys

TOL = 0.1
# Sheet frame, border ticks and title block: not part of the drawing.
AREA = (12.5, 828.5, 12.5, 581.5)
TITLE = (720.0, 550.0)

TOKEN = re.compile(r'<g class="stroked-text"><desc>(.*?)</desc>'
                   r'|<path\b[^>]*?\sd="([^"]*)"|(</g>)', re.S)


def _points(d):
    # Wires come as "M x y L x y"; symbol bodies as "M x,y x,y ... Z"
    # (closed: Z joins back to the first point).
    pts = [tuple(map(float, p)) for p in
           re.findall(r"(-?\d+\.?\d*)[\s,]+(-?\d+\.?\d*)", d)]
    if pts and d.rstrip().endswith("Z"):
        pts.append(pts[0])
    return pts


def _in_area(x, y):
    x0, x1, y0, y1 = AREA
    return x0 < x < x1 and y0 < y < y1 and not (x > TITLE[0] and y > TITLE[1])


def parse(path):
    svg = open(path).read()
    texts, segs = [], []
    seen = set()
    cur = None
    for m in TOKEN.finditer(svg):
        desc, d, end = m.groups()
        if desc is not None:
            cur = [desc, []]
        elif d is not None:
            pts = _points(d)
            if cur is not None:
                cur[1].extend(pts)
            else:
                segs.extend(zip(pts, pts[1:]))
        elif end and cur is not None:
            if cur[1]:
                xs, ys = zip(*cur[1])
                box = (min(xs) + TOL, max(xs) - TOL, min(ys) + TOL,
                       max(ys) - TOL)
                cx, cy = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
                # KiCad plots some symbols twice; keep one copy.
                item = (cur[0], tuple(round(v, 2) for v in box))
                if _in_area(cx, cy) and item not in seen:
                    seen.add(item)
                    texts.append((cur[0], box))
            cur = None
    segs = [s for s in segs if _in_area(*s[0]) and _in_area(*s[1])]
    return texts, segs


def _seg_hits_box(a, b, box):
    # Liang-Barsky clip of segment ab against the box.
    x0, x1, y0, y1 = box
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, ax - x0), (dx, x1 - ax), (-dy, ay - y0), (dy, y1 - ay)):
        if p == 0:
            if q < 0:
                return False
            continue
        r = q / p
        if p < 0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 > t1:
            return False
    return True


def _boxes_hit(p, q):
    return p[0] < q[1] and q[0] < p[1] and p[2] < q[3] and q[2] < p[3]


def main():
    texts, segs = parse(sys.argv[1] if len(sys.argv) > 1 else "../desk.svg")
    line_hits = []
    for s, box in texts:
        if any(_seg_hits_box(a, b, box) for a, b in segs):
            line_hits.append((s, box))
    text_hits = [(texts[i], texts[j])
                 for i in range(len(texts)) for j in range(i + 1, len(texts))
                 if _boxes_hit(texts[i][1], texts[j][1])]

    print(f"{len(line_hits)} text-over-line, {len(text_hits)} text-over-text")
    for s, b in line_hits:
        print(f"  line  {s!r:28} at ({b[0]:.1f}, {b[2]:.1f})")
    for (s1, b1), (s2, b2) in text_hits:
        print(f"  text  {s1!r} / {s2!r} at ({b1[0]:.1f}, {b1[2]:.1f})")


if __name__ == "__main__":
    main()
