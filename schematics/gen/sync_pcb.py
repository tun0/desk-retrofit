#!/usr/bin/env python3
"""Bring a .kicad_pcb's footprints and pad nets in line with its schematic.

The scripted equivalent of KiCad's "Update PCB from Schematic": adds
footprints the schematic has and the board lacks, swaps any whose library
footprint changed (keeping position and rotation), deletes ones the
schematic no longer has, and reassigns every pad's net from the netlist.
New footprints land in a column right of the board outline, to be placed.
Board-only footprints (mounting holes, wire jumpers) are left alone.

Tracks are not touched, so after a net change some may be left on the
wrong net: re-route with reroute_pcb.py.

Usage (from schematics/gen/):
    python3 sync_pcb.py ../desk.kicad_pcb [../desk.kicad_sch] [--refresh REF ...]

--refresh reloads the named footprints from the library even if their
name is unchanged (after editing a footprint in local.pretty).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK_FP_DIR = "/usr/share/kicad/footprints"
LOCAL_LIBS = {"local": os.path.join(HERE, "local.pretty")}


def parse_netlist(path):
    s = open(path).read()
    comps = {}
    for block in s.split("(comp\n")[1:]:
        ref = re.search(r'\(ref "([^"]+)"', block).group(1)
        fp = re.search(r'\(footprint "([^"]*)"', block)
        val = re.search(r'\(value "([^"]*)"', block).group(1)
        tstamp = re.search(r'\(tstamps "([^"]+)"', block).group(1)
        dnp = '(name "dnp")' in block.split("(sheetpath")[0]
        comps[ref] = (fp.group(1) if fp else None, val, tstamp, dnp)
    nets = {}
    for block in s.split("(net\n")[1:]:
        name = re.search(r'\(name "([^"]*)"', block).group(1)
        nets[name] = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block)
    return comps, nets


def main():
    args = sys.argv[1:]
    refresh = set()
    if "--refresh" in args:
        i = args.index("--refresh")
        refresh = set(args[i + 1:])
        args = args[:i]
    pcb = os.path.abspath(args[0])
    sch = os.path.abspath(args[1]) if len(args) > 1 else os.path.splitext(pcb)[0] + ".kicad_sch"
    pro = os.path.splitext(pcb)[0] + ".kicad_pro"

    with tempfile.TemporaryDirectory() as tmp:
        net_path = os.path.join(tmp, "n.net")
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadsexpr",
                        "-o", net_path, sch], check=True, capture_output=True)
        comps, nets = parse_netlist(net_path)

    # pcbnew's Save() can overwrite the project file with defaults; see
    # reroute_pcb.py's header.
    pro_backup = None
    if os.path.exists(pro):
        pro_backup = pro + ".sync-backup"
        shutil.copy2(pro, pro_backup)
    try:
        import pcbnew
        b = pcbnew.LoadBoard(pcb)
        for fp in b.GetFootprints():
            # Mounting holes are mechanical: not in the schematic, so mark
            # them board-only, or parity DRC reports them as extra.
            if str(fp.GetFPID().GetLibItemName()).startswith("MountingHole"):
                fp.SetBoardOnly(True)
        on_board = {fp.GetReference(): fp for fp in b.GetFootprints()}
        edge = b.GetBoardEdgesBoundingBox()
        stage_x = edge.GetRight() + pcbnew.FromMM(15)
        stage_y = edge.GetTop()

        # Only parts with a footprint belong on the board (connectors and
        # parts inside the leg/handset have none).
        wanted = {r: c for r, c in comps.items() if c[0]}

        for ref, fp in on_board.items():
            if ref not in wanted and not fp.IsBoardOnly():
                b.Remove(fp)
                print(f"removed {ref}")

        for ref, (fpid, val, tstamp, dnp) in sorted(wanted.items()):
            lib, name = fpid.split(":", 1)
            old = on_board.get(ref)
            if (old is not None and ref not in refresh
                    and str(old.GetFPID().GetLibItemName()) == name):
                fp = old
                fp.SetFPID(pcbnew.LIB_ID(lib, name))  # some lack the nickname
            else:
                lib_dir = LOCAL_LIBS.get(lib, os.path.join(STOCK_FP_DIR, lib + ".pretty"))
                fp = pcbnew.FootprintLoad(lib_dir, name)
                if fp is None:
                    sys.exit(f"{ref}: footprint {fpid} not found in {lib_dir}")
                fp.SetFPID(pcbnew.LIB_ID(lib, name))
                if old is not None:
                    fp.SetPosition(old.GetPosition())
                    fp.SetOrientation(old.GetOrientation())
                    if old.IsFlipped():
                        fp.Flip(fp.GetPosition(), False)
                    b.Remove(old)
                    print(f"replaced {ref} -> {fpid}")
                else:
                    fp.SetPosition(pcbnew.VECTOR2I(stage_x, stage_y))
                    stage_y += pcbnew.FromMM(12)
                    print(f"added {ref} ({fpid}), staged right of the board")
                b.Add(fp)
            fp.SetReference(ref)
            fp.SetValue(val)
            fp.SetDNP(dnp)
            fp.SetPath(pcbnew.KIID_PATH("/" + tstamp))

        refs = {fp.GetReference(): fp for fp in b.GetFootprints()}
        pad_net = {}
        for name, nodes in nets.items():
            for ref, pin in nodes:
                if ref in refs:
                    pad_net[(ref, pin)] = name
        netinfo = {}
        for name in set(pad_net.values()):
            ni = b.FindNet(name)
            if ni is None:
                ni = pcbnew.NETINFO_ITEM(b, name)
                b.Add(ni)
            netinfo[name] = ni
        changed = 0
        for ref, fp in refs.items():
            if fp.IsBoardOnly():
                continue
            for pad in fp.Pads():
                name = pad_net.get((ref, pad.GetNumber()))
                if name is None:
                    if pad.GetNetCode() != 0:
                        pad.SetNetCode(0)
                        changed += 1
                elif pad.GetNetname() != name:
                    pad.SetNet(netinfo[name])
                    changed += 1
        print(f"{changed} pad net(s) changed")
        b.Save(pcb)
    finally:
        if pro_backup:
            shutil.move(pro_backup, pro)


if __name__ == "__main__":
    main()
