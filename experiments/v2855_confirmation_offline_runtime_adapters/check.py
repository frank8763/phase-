"""Run bounded model-free G1 adapter checks on three Phase cores."""

import argparse
import ast
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from time import monotonic_ns
from types import SimpleNamespace
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2855_confirmation_offline_runtime_adapters"
sys.path.insert(0, str(ROOT / "experiments/v2854_confirmation_input_adapter"))
from inputs import BASE_MAP, DESIGN, DWA_CONFIG, digest, encode, read, verify_design

FIXTURE = "runs/v2824_north_offset_dynamic_pair/positive-rp-ccr/drive/vehicle/paired/assets/isolated_indoor.xml"
DWA_ENTRY = "experiments/v2644_staggered_signed_native_entry/run.py"
NOISE = "experiments/v733_early_low_translation_scan/sensor_model.py"
RAY_BACKEND = "runtime/mk-mini/training/phase14_lidar_depth_nav/envs/phase14_sensor_utils.py"
NOISE_PARAMS = "runtime/home/mkmini_g11b_budget162_confirmatory_v1_1/g11b_budget162_confirmatory_v1.py"
V2854 = ROOT / "runs/v2854_confirmation_input_adapter"


def reject(call, kind=ValueError):
    try:
        call()
    except kind:
        return
    raise AssertionError("Expected an invalid input to be rejected")


def verify_scene_and_axes(registration):
    import numpy as np

    from scene import actor_position, coordinates, overlay
    from tracking import AxisFrame, CausalTracker, PUBLIC_SUPPORT

    fixture = ET.parse(ROOT / FIXTURE).getroot()
    world = fixture.find("worldbody")
    baseline = read(ROOT / BASE_MAP)
    # Restore the registered base rows in an XML-only fixture. The archived
    # historical XML uses different geometry in several untouched rectangles.
    for index, (x, y, hx, hy) in enumerate(baseline["known_rectangles"]):
        node, = world.findall(f"geom[@name='real_rect_obs_{index}']")
        (_, _, z), (_, _, hz) = coordinates(node)
        node.attrib.update(pos=f"{x} {y} {z}", size=f"{hx} {hy} {hz}")
    fixture_bytes = ET.tostring(fixture)
    public = read(V2854 / "SCENE.json")["results"]
    layouts = {row["layout_id"]: row for row in registration["layouts"]}
    for task in public["evaluator_bindings"]:
        key = task["task_id"].split("_", 1)[0]
        actor = task["actor"]
        edits = public["rectangle_edits"][key]
        raw, names = overlay(fixture_bytes, edits, actor)
        output = ET.fromstring(raw).find("worldbody")
        changed = {f"real_rect_obs_{edit['base_index']}": edit["registered_xy_half_extents"] for edit in edits}
        assert set(names) == changed.keys()
        for before in world.findall("geom"):
            name = before.attrib["name"]
            matches = output.findall(f"geom[@name='{name}']")
            if name == "real_circle_obs_10" and actor is not None:
                assert not matches
                continue
            after, = matches
            if name in changed:
                pos, size = coordinates(after)
                assert [*pos[:2], *size[:2]] == changed[name]
                assert coordinates(before)[0][2] == pos[2] and coordinates(before)[1][2] == size[2]
                assert {k: v for k, v in before.attrib.items() if k not in ("pos", "size")} == {
                    k: v for k, v in after.attrib.items() if k not in ("pos", "size")
                }
            else:
                assert before.attrib == after.attrib
        bodies = output.findall("body[@name='phase_dynamic_actor']")
        assert len(bodies) == (actor is not None)
        if actor is not None:
            assert bodies[0].get("mocap") == "true"
            assert tuple(map(float, bodies[0].get("pos").split())) == (*actor_position(actor, 0.), 0.)
            family = layouts[key]["family"]
            axis, lo, hi = PUBLIC_SUPPORT[family]
            assert tuple(actor["axis_xy"]) == axis
            for i in range(2):
                extent = actor["amplitude_m"] * abs(axis[i])
                assert lo[i] <= actor["anchor_xy"][i] - extent <= actor["anchor_xy"][i] + extent <= hi[i]
    first = next(iter(public["rectangle_edits"].values()))
    reject(lambda: overlay(fixture_bytes, first[:2], None))

    # The injected tracker has a box fixed in the tracker frame. Check all
    # fallback stages and both result transforms against world-frame bounds.
    forecast_cases = 0
    for family, (_, lo, hi) in PUBLIC_SUPPORT.items():
        frame = AxisFrame(family)
        a, b = sorted_corners(frame.to_tracker, lo, hi)
        mid = (a + b) / 2
        spread = (b - a) / 4
        cell = np.array([[mid - spread, mid + spread]])
        seen = []
        gate = SimpleNamespace(estimate=None, observe=seen.append)
        gate.bundle = lambda: {"tracked_at_s": seen[-1]["time"], "lo": cell[None, :, 0], "hi": cell[None, :, 1]}
        config = {"known": baseline, "actuator_ids": [], "limits": [], "slew_per_second": [], "dt": .01}
        tracker = CausalTracker(lambda _: gate, config, family)
        union = SimpleNamespace(future_cells=lambda boxes, ages: (
            np.broadcast_to(boxes[:, 0], (len(ages), len(boxes), 2)),
            np.broadcast_to(boxes[:, 1], (len(ages), len(boxes), 2)),
        ))
        periodic = SimpleNamespace(bounds=lambda history, ages: (
            np.full(len(ages), mid[1] - spread[1] / 2),
            np.full(len(ages), mid[1] + spread[1] / 2),
        ))
        packet = {"native_tick": 0, "time": 0., "xy": [1.25, -2.], "yaw": .4, "ranges": [3.] * 32}
        tracker.observe(packet)
        assert seen[0]["ranges"] == packet["ranges"] and seen[0]["xy"] == frame.to_tracker(packet["xy"]).tolist()
        ages = np.arange(4301) * .01
        assert tracker.bounds(ages, periodic, union, axis_only=False)[0] == "public_strip"
        gate.estimate = {"outer_state_cells": cell}
        for tick in range(5, 155, 5):
            tracker.observe(dict(packet, native_tick=tick, time=.01 * tick))
        mode, box = tracker.bounds(ages, periodic, union, axis_only=True)
        assert mode == "axis_cells"
        expected = sorted_corners(lambda xy: (float(xy[1]), -float(xy[0])) if frame.rotate else xy,
                                  mid - spread, mid + spread)
        assert all(np.allclose(side, want, rtol=0., atol=1e-12) for side, want in zip(box, expected, strict=True))
        mode, narrow = tracker.bounds(ages, periodic, union, axis_only=False)
        assert mode == "periodic_history" and np.all(narrow[0] >= box[0]) and np.all(narrow[1] <= box[1])
        reject(lambda: tracker.observe(dict(packet, native_tick=160, time=1.6)))
        reject(lambda: frame.packet(dict(packet, actor_truth="sentinel")))
        forecast_cases += 3
    return {"xml_tasks": 144, "registered_rectangle_bindings": 144,
            "dynamic_sweeps_in_public_support": 96, "forecast_stub_cases": forecast_cases,
            "historical_assembly_sha256": digest((ROOT / FIXTURE).read_bytes()),
            "compiled_model_checked": False}


def sorted_corners(transform, lo, hi):
    import numpy as np

    corners = np.asarray([transform((x, y)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1])])
    return corners.min(axis=0), corners.max(axis=0)


def verify_sensor_and_dwa(registration):
    import numpy as np

    from dwa import forward_query
    from observation import lidar_packet, public_packet

    sys.path.insert(0, str((ROOT / RAY_BACKEND).parent))
    sys.path.insert(0, str((ROOT / NOISE).parent))
    from sensor_model import corrupt

    assert Path(corrupt.__code__.co_filename).resolve() == ROOT / NOISE
    raw = np.linspace(.05, .95, 32, dtype=np.float32)
    groups = {}
    test_count = 0
    for task in read(V2854 / "SCENE.json")["results"]["evaluator_bindings"]:
        binding = task["sensor"]
        key = task["task_id"].split("_", 1)[0]
        outputs = []
        for tick in (0, 5, 50, 2200, 26400):
            packet = lidar_packet(binding, tick, tick * .01, (.125, -.25), .5, raw, corrupt)
            assert packet["ranges"] == (corrupt(raw, binding["seed"], tick // 5, "lidar", 3.) * 3.).tolist()
            assert public_packet(dict(packet, actor={"truth": "sentinel"}, raw_lidar=[0.] * 32)) == packet
            outputs.append(digest(encode(packet)))
        assert groups.setdefault(key, outputs) == outputs
        test_count += len(outputs)
    reject(lambda: lidar_packet(binding, 7, .07, (0., 0.), 0., raw, corrupt))
    reject(lambda: lidar_packet(binding, 5, .06, (0., 0.), 0., raw, corrupt))
    reject(lambda: lidar_packet(dict(binding, call_offset=1), 5, .05, (0., 0.), 0., raw, corrupt))

    # Compile only the single frozen forwarding function. Importing its
    # source file would transitively import run/solver code.
    path = ROOT / DWA_ENTRY
    source = ast.parse(path.read_bytes(), str(path))
    function, = [node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == "dwa"]
    namespace = {"np": np, "math": math}
    exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
    entry = SimpleNamespace(dwa=namespace["dwa"])
    config_path = ROOT / DWA_CONFIG
    source_rows = read(DESIGN / "SOURCE_BINDINGS.json")["entries"]["DWA"]
    config_sha, = (row["sha256"] for row in source_rows if row["path"] == DWA_CONFIG)
    manifest = {"fixture": "public forward proposal"}
    calls = []

    def bind(module, bound, cfg):
        assert module is np and bound is manifest and cfg == read(config_path)

        def fake_reply(state, target, points):
            calls.append((state.tolist(), target, len(points)))
            return (.08, 0.), None

        return fake_reply, {"mock_calls": 1}, {}, {}, cfg

    reference = SimpleNamespace(bind=bind)
    view = SimpleNamespace(body=lambda: (0., 0., 0., 0., 0.),
                           scan=lambda: {"ranges": [3.] * 32, "yaw": 0., "xy": [0., 0.]})
    task = {"leg": [[-.3, 0., 0.], [.2, 0., 0.], [.7, 0., 0.]]}
    reply = forward_query(entry, reference, config_path, config_sha, manifest, view, task)
    assert reply["command"] == [.08, 0.] and reply["subgoal"] == [1., 0.] and len(calls) == 1
    reject(lambda: forward_query(entry, reference, config_path, "0" * 64, manifest, view, task))
    assert set(groups) == {row["layout_id"] for row in registration["layouts"]}
    dependencies = [DWA_ENTRY, DWA_CONFIG, NOISE, RAY_BACKEND, NOISE_PARAMS,
                    "experiments/v1676_dwa_bounded_proposal/reference.py"]
    return {"lidar_packets": test_count, "same_pose_clock_seed_groups": len(groups),
            "dwa_mock_forward_calls": len(calls), "dwa_min_speed": 0.,
            "source_sha256": {name: digest((ROOT / name).read_bytes()) for name in dependencies}}


def verify_budget(_registration):
    from budget import BrakeAuthority, DecisionBudget, DecisionTimeout, finish_decision, PREDICTION_FLOOR_M

    class Clock:
        now = 0.

        def __call__(self):
            return self.now

    clock = Clock()
    budget = DecisionBudget(clock)
    root = "a" * 64
    tick = 2200
    floor = PREDICTION_FLOOR_M
    proof = {"native": tick, "legal": True, "admitted": True, "predicted_steps": 2200,
             "actor_lower_m": floor, "static_lower_m": floor}
    backup = BrakeAuthority.from_proof(decision_tick=tick, motion_ticks=0, end_tick=tick + 2200,
                                       root_sha256=root, proof=proof, dynamic=True)
    reply = dict(decision_tick=tick, decision_root_sha256=root, motion_ticks=80, end_tick=tick + 2280,
                 proof=dict(proof, predicted_steps=2280))
    accepted = finish_decision(budget, reply, backup, tick, root, root, dynamic=True)
    assert accepted["brake"].remaining(tick + 80, root) == 2200
    reject(lambda: finish_decision(budget, dict(reply, end_tick=tick + 2279), backup, tick, root, root, dynamic=True))
    reject(lambda: finish_decision(budget, dict(reply, decision_root_sha256="b" * 64), backup, tick, root, root, dynamic=True))
    reject(lambda: finish_decision(budget, dict(reply, proof=dict(reply["proof"], actor_lower_m=floor - 1e-9)),
                                   backup, tick, root, root, dynamic=True))
    clock.now = 60.
    assert finish_decision(budget, reply, backup, tick, root, root, dynamic=True) == {
        "action": "retained_brake", "remaining_ticks": 2200,
    }
    reject(lambda: finish_decision(budget, reply, backup, tick, "b" * 64, root, dynamic=True))
    assert backup.remaining(tick + 500, root) == 1700
    assert DecisionBudget(seconds=3.).worker([sys.executable, "-B", "-c", "print('echo')"]) == b"echo\n"
    reject(lambda: DecisionBudget(seconds=.15).worker(
        [sys.executable, "-B", "-c", "import time; time.sleep(2)"]), DecisionTimeout)
    return {"mock_reply_accepted": True, "deadline_late_reply_discarded": True,
            "hard_worker_timeout_verified": True, "full_brake_ticks": 2200,
            "retained_ticks_after_500_tick_wait": 1700, "physical_brake_executed": False}


def main():
    lanes = {"scene": (4, verify_scene_and_axes), "interfaces": (5, verify_sensor_and_dwa),
             "budget": (6, verify_budget)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lane", choices=lanes)
    args = parser.parse_args()
    cpu, check = lanes[args.lane]
    assert os.sched_getaffinity(0) == {cpu}
    start = monotonic_ns()
    verify_design()
    previous = read(V2854 / "CHECKPOINT.json")
    for name, expected in previous["sha256"].items():
        assert digest((ROOT / name).read_bytes()) == expected, name
    old = read(ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json")
    new = read(DESIGN / "ASSIGNMENTS.json")
    for ledger, count in ((old, 96), (new, 672)):
        assert Counter(row["classification"] for row in ledger["assignments"]) == {"unexecuted": count}
    result = check(read(DESIGN / "REGISTRATION.json"))
    OUT.mkdir(exist_ok=True)
    receipt = {"lane": args.lane, "cpu": cpu, "started_monotonic_ns": start,
               "finished_monotonic_ns": monotonic_ns(), "result": result,
               "new_vehicle_steps": 0, "new_model_loads": 0, "new_solver_calls": 0, "new_replays": 0}
    with (OUT / f"{args.lane.upper()}.json").open("xb") as stream:
        stream.write(encode(receipt))
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
