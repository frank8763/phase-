#!/usr/bin/env python3
"""Offline validation for the V2850 registration package. No simulation or queue claim."""
import json, hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
reg=json.loads((HERE/"REGISTRATION.json").read_text())
tasks=json.loads((HERE/"TASKS.json").read_text())["tasks"]
assign=json.loads((HERE/"ASSIGNMENTS.json").read_text())["assignments"]
assert reg["status"]=="REGISTERED_PREPARATION_ONLY"
assert len(reg["layouts"])==6 and len(tasks)==24 and len(assign)==96
assert (HERE / "PROTOCOL.md").is_file()
assert len({layout["layout_id"] for layout in reg["layouts"]})==6
assert len({layout["seed"] for layout in reg["layouts"]})==6
assert {t["layout_split"] for t in tasks}=={"development","held_out"}
assert sum(t["layout_split"]=="development" for t in tasks)==12
assert sum(t["layout_split"]=="held_out" for t in tasks)==12
assert len({t["task_id"] for t in tasks})==24
assert len({a["assignment_id"] for a in assign})==96
for t in tasks:
    assert t["method_order"]==list(dict.fromkeys(t["method_order"]))
    assert set(t["method_order"])==set(reg["methods"])
for layout in reg["layouts"]:
    assert len(layout["pairs"])==2 and len(layout["phases"])==2
    for rect in layout["replace_rectangles"].values(): assert len(rect)==4 and rect[2]>0 and rect[3]>0
assert not (HERE / "QUEUE.once").exists()
print("V2850 REGISTRATION PASS: 6 layouts, 24 tasks, 96 method assignments, zero execution")
