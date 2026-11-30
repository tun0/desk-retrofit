#!/usr/bin/env python3
"""Flag wire runs whose length is off the sheet's length standard -
cosmetic only, but uneven stubs are what makes a sheet look untidy.

Unit u = 2.54 mm (0.1"). A run is a wire path through plain corners from
one end to the other, stopping at pins, junctions, labels and power
symbols. Rules:

  pin -> power/GND symbol   2u by default, +1u steps (3u, 4u, ...)
  pin -> label              1u by default, +1u steps
  pin -> pin, straight      4u by default, 2u in tight spots, +1u steps

so in practice every such run is a whole number of u at or above its
minimum. Runs longer than ROUTING are routing, not stubs, and are not
checked. Power symbols sharing a row with at least ALIGNED - 1 others of
the same net are a deliberately aligned row (SUPPLY's GND row, the
watchdog's +5V row) and keep whatever stub that row gives them.

Usage: python3 find_wire_lengths.py [-v]   (-v also lists runs above
       their default length, for review)
"""
import sys
from collections import Counter, defaultdict

import _trace as t

U = 2.54
ROUTING = 5 * U
ALIGNED = 3
VERBOSE = "-v" in sys.argv
MIN = {"pwr": 2 * U, "lbl": U, "pin": 2 * U}


def _r(p):
    return (round(p[0], 2), round(p[1], 2))


def main():
    s = t.sch.s
    pins = {}
    for ref, units in s.placed.items():
        if ref.startswith("#"):
            continue
        for unit, (sym, *_rest) in units.items():
            for pin in getattr(sym, "pins_by_unit", {}).get(unit, sym.pins):
                pins[_r(s.pin(ref, pin[0], unit=unit))] = f"{ref}.{pin[0]}"

    # Power symbols: tap()/gnd_tap() place them 1.27 past the wire end
    # they draw, so the symbol's own anchor is the run's far end.
    pwr = {}
    rows = Counter()
    for ref, sym, x, y in t.places:
        if ref.startswith("#PWR"):
            key = (sym.name, round(y, 2))
            rows[key] += 1
            pwr[_r((x, y))] = key
    labels = {_r(p) for p in t.labels}

    adj = defaultdict(set)
    for x1, y1, x2, y2 in t.segs:
        a, b = _r((x1, y1)), _r((x2, y2))
        adj[a].add(b)
        adj[b].add(a)
    juncs = {_r(p) for p in t.junctions}

    def is_end(p):
        return (len(adj[p]) != 2 or p in juncs or p in pins or p in pwr
                or p in labels)

    def kind(p):
        if p in pwr:
            return "pwr"
        if p in labels:
            return "lbl"
        if p in pins:
            return "pin"
        return None

    bad, seen = [], set()
    for p in list(adj):
        if not is_end(p):
            continue
        for n in adj[p]:
            if (p, n) in seen:
                continue
            path = [p, n]
            while not is_end(path[-1]):
                path.append(next(q for q in adj[path[-1]] if q != path[-2]))
            for a, b in zip(path, path[1:]):
                seen.update({(a, b), (b, a)})
            a, b = path[0], path[-1]
            if a == b:  # a closed loop, not a run
                continue
            length = round(sum(abs(c[0] - d[0]) + abs(c[1] - d[1])
                               for c, d in zip(path, path[1:])), 2)
            ka, kb = kind(a), kind(b)
            if "pwr" in (ka, kb) and "pin" in (ka, kb):
                key = pwr[a if ka == "pwr" else b]
                if rows[key] >= ALIGNED:
                    continue
                k = "pwr"
            elif "lbl" in (ka, kb) and "pin" in (ka, kb):
                k = "lbl"
            elif ka == kb == "pin" and len(path) == 2:
                k = "pin"
            else:
                continue
            if length > ROUTING:
                continue
            where = pins.get(a) or pins.get(b)
            if VERBOSE and length > MIN[k] + 0.01:
                print(f"  (long {k} {length:6.2f} at {where})")
            steps = length / U
            if length < MIN[k] - 0.01 or abs(steps - round(steps)) > 0.01:
                bad.append((k, length, where))

    print(f"{len(bad)} off-standard runs")
    for k, length, where in sorted(bad, key=lambda b: (b[0], b[2])):
        print(f"  {k}  {length:6.2f}  at {where}")


if __name__ == "__main__":
    main()
