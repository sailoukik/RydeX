#!/usr/bin/env python3
"""Compares a netlist exported by KiCad (kicadsexpr) with the list in gen_power_sheet.py."""
import re
import sys

from gen_power_sheet import block_at, parts

text = open(sys.argv[1]).read()
got = set()
for m in re.finditer(r"\(net\s+\(code", text):
    nodes = re.findall(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', block_at(text, m.start()))
    name = re.search(r'\(name "([^"]*)"\)', block_at(text, m.start())).group(1).split("/")[-1]
    got |= {(name, r, p) for r, p in nodes if not name.startswith("unconnected-")}
want = {(net, ref, pin) for ref, *_, nets in parts() for pin, net in nets.items() if net}
for label, diff in (("missing from drawing", want - got), ("extra in drawing", got - want)):
    for d in sorted(diff):
        print(label, *d)
print(f"{len(want)} connections expected, {len(want & got)} match")
sys.exit(want != got)
