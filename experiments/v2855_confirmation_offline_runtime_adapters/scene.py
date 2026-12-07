"""Apply registered scene edits to assembly XML without loading a model."""

import math
from xml.etree import ElementTree as ET


def coordinates(box):
    pos = tuple(map(float, box.attrib["pos"].split()))
    size = tuple(map(float, box.attrib["size"].split()))
    if len(pos) != 3 or len(size) != 3 or box.get("type") != "box":
        raise ValueError("Expected a direct world box with position and half sizes")
    return pos, size


def actor_position(actor, time_s):
    if not math.isfinite(time_s) or time_s < 0:
        raise ValueError("Actor clock must be a finite, nonnegative time")
    displacement = actor["amplitude_m"] * math.sin(
        actor["omega_rad_s"] * time_s + actor["phase_rad"]
    )
    return tuple(x + direction * displacement
                 for x, direction in zip(actor["anchor_xy"], actor["axis_xy"], strict=True))


def overlay(assembly, edits, actor):
    tree = ET.fromstring(assembly)
    world, = tree.findall("worldbody")
    candidates = [box for box in world.findall("geom")
                  if box.get("name", "").startswith("real_rect_obs_")]
    names = set()
    # Resolve before rewriting so a replacement can't affect a later match.
    patches = []
    for edit in edits:
        matches = []
        for box in candidates:
            pos, size = coordinates(box)
            if all(abs(a - b) <= 1e-7 for a, b in zip(
                (*pos[:2], *size[:2]), edit["base_xy_half_extents"], strict=True
            )):
                matches.append((box, pos[2], size[2]))
        match, = matches
        name = match[0].attrib["name"]
        if name in names:
            raise ValueError("Ambiguous registered geometry binding")
        names.add(name)
        patches.append((match, edit["registered_xy_half_extents"]))
    if len(patches) != 3:
        raise ValueError("Expected all three registered rectangle edits")
    for (box, z, half_z), (x, y, hx, hy) in patches:
        box.set("pos", f"{x} {y} {z}")
        box.set("size", f"{hx} {hy} {half_z}")

    if world.findall("body[@name='phase_dynamic_actor']"):
        raise ValueError("Base already contains an active actor body")
    if actor is not None:
        geom, = world.findall("geom[@name='real_circle_obs_10']")
        if geom.get("type") != "cylinder" or actor["radius_m"] != .10:
            raise ValueError("Unexpected actor geometry or radius")
        x, y = actor_position(actor, 0.)
        world.remove(geom)
        body = ET.SubElement(world, "body", name="phase_dynamic_actor", mocap="true", pos=f"{x} {y} 0")
        geom.attrib.update(pos="0 0 .22", size=".10 .20", contype="1", conaffinity="1", rgba=".9 .25 .08 1")
        body.append(geom)
    return ET.tostring(tree, encoding="utf-8"), sorted(names)
