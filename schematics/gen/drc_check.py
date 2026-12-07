#!/usr/bin/env python3
"""DRC a board with schematic parity; fail on anything but silkscreen.

Silkscreen overlaps are accepted on these boards (cosmetic). Everything
else fails: copper violations, unrouted nets, and any footprint/symbol
mismatch. Parity is the check whose absence let the first fab board ship
with 42 unconnected devkit pads (README §5 item 14).

Usage (from schematics/gen/): python3 drc_check.py ../desk.kicad_pcb [...]
"""
import os
import re
import subprocess
import sys
import tempfile

ACCEPTED = re.compile(r"^silk_")

failed = False
for pcb in sys.argv[1:]:
    pcb = os.path.abspath(pcb)  # kicad-cli asserts on a relative schematic path
    with tempfile.TemporaryDirectory() as tmp:
        rpt = os.path.join(tmp, "drc.rpt")
        subprocess.run(["kicad-cli", "pcb", "drc", "--schematic-parity", "--severity-all",
                        "-o", rpt, pcb], check=True, capture_output=True)
        text = open(rpt).read()
    kinds = re.findall(r"^\[(\w+)\]", text, re.M)
    bad = sorted({k for k in kinds if not ACCEPTED.match(k)})
    accepted = sum(1 for k in kinds if ACCEPTED.match(k))
    name = os.path.basename(pcb)
    if bad:
        failed = True
        counts = ", ".join(f"{k} x{kinds.count(k)}" for k in bad)
        print(f"{name}: FAIL - {counts}")
    else:
        print(f"{name}: ok (parity clean, fully routed; {accepted} silkscreen warnings accepted)")
sys.exit(1 if failed else 0)
