#!/usr/bin/env python3
"""Detect junction dots where fewer than three connections meet.

A dot says "these wires join here"; on a plain corner or a straight run it
is noise, and it can hide a real missing joint elsewhere. Arms counted at
each dot: a wire ending there (1), a wire passing through (2), a symbol
pin there (1). Fewer than 3 is superfluous.

Usage: python3 find_junctions.py
"""
import _trace
from _trace import segs, junctions
import sch


def arms(x, y):
    n = 0
    for x1, y1, x2, y2 in segs:
        if (x1, y1) == (x, y) or (x2, y2) == (x, y):
            n += 1
        elif (x1 == x2 == x and min(y1, y2) < y < max(y1, y2)) or \
             (y1 == y2 == y and min(x1, x2) < x < max(x1, x2)):
            n += 2
    s = sch.s
    for ref, units in s.placed.items():
        for unit, (sym, *_rest) in units.items():
            pins = (sym.pins_by_unit.get(unit, []) if hasattr(sym, "pins_by_unit")
                    else sym.pins)
            for pin in pins:
                if s.pin(ref, pin[0], unit) == (x, y):
                    n += 1
    return n


bad = sorted({j for j in junctions if arms(*j) < 3})
print(f"{len(bad)} superfluous junctions")
for x, y in bad:
    print(f"  at ({x}, {y})")
