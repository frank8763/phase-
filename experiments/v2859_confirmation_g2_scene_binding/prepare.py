"""Bind archived world-body circles to the frozen public map for compilation."""

import os
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2858_confirmation_g2_entry import check as entry

OUT = ROOT / "runs/v2859_confirmation_g2_scene_binding"


def main():
    assert os.sched_getaffinity(0) == {4}
    entry.inputs.verify_design()
    known = entry.inputs.read(ROOT / entry.inputs.BASE_MAP)["known_circles"]
    design = entry.inputs.DESIGN
    registered = entry.inputs.read(design / "REGISTRATION.json")["layouts"]
    assert all(layout["known"]["known_circles"] == known for layout in registered)
    tree = ET.parse(entry.ASSEMBLY)
    world = tree.getroot().find("worldbody")
    changes = []
    for i, (x, y, radius) in enumerate(known):
        node, = world.findall(f"geom[@name='real_circle_obs_{i}']")
        assert node.attrib["type"] == "cylinder"
        old_pos, old_size = node.attrib["pos"].split(), node.attrib["size"].split()
        before = [*map(float, old_pos[:2]), float(old_size[0])]
        after = [x, y, radius]
        if before != after:
            node.attrib.update(pos=f"{x} {y} {old_pos[2]}", size=f"{radius} {old_size[1]}")
            changes.append({"name": node.attrib["name"], "before": before, "after": after})
    assert [row["name"] for row in changes] == ["real_circle_obs_5"]
    OUT.mkdir()
    template = OUT / "REGISTERED_TEMPLATE.xml"
    with template.open("xb") as stream:
        tree.write(stream, encoding="utf-8")
    entry.save(OUT / "TEMPLATE_BINDING.json", {
        "original": str(entry.ASSEMBLY.relative_to(ROOT)),
        "original_sha256": entry.inputs.digest(entry.ASSEMBLY.read_bytes()),
        "template_sha256": entry.inputs.digest(template.read_bytes()),
        "frozen_public_circles": len(known), "changed": changes,
    })


if __name__ == "__main__":
    main()
