"""Generate the fixed V2852 input ledger without importing the vehicle stack."""

import json
import math
import os
from pathlib import Path
import random


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2852_confirmation_redesign"
BASE_MAP = ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json"
FAMILIES = (
    "horizontal_opening",
    "horizontal_approach",
    "vertical_opening",
    "vertical_approach",
)
CORE = ("RP-CCR", "RPP", "DWA", "MPPI")
AXIS = "RP-CCR-AXIS"
CONDITIONS = ("static", "dynamic_A", "dynamic_B")
ARM_CAP_S = 2400
TRANSPORT_PER_ARM_CAP_S = 600
COUNTS = {
    "development_layouts": 8,
    "heldout_layouts": 40,
    "layouts": 48,
    "task_identities": 144,
    "static_four_method_assignments": 192,
    "dynamic_four_method_assignments": 384,
    "dynamic_axis_additional_assignments": 96,
    "all_assignments": 672,
    "development_assignments": 112,
    "heldout_assignments": 560,
}


def write_json(path, value):
    # Exclusive creation protects the registered inputs and their denominator.
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def layout(base, split, family_index, draw):
    family = FAMILIES[family_index]
    held_out = split == "held_out"
    label = f"{'H' if held_out else 'D'}{family_index + 1}{draw + 1:02d}"
    seed = 28520000 + 10000 * held_out + 100 * family_index + draw
    rng = random.Random(seed)

    def sample(low, high):
        return round(rng.uniform(low, high), 6)

    horizontal = family.startswith("horizontal")
    near_opening = family.endswith("opening")
    shift, opening = sample(-.22, .22), sample(1.95, 2.25)
    left, right = sample(-3.70, -3.50), sample(3.50, 3.70)
    rectangles = list(base["known_rectangles"])
    if horizontal:
        center = sample(-1.39, -1.23)
        transverse = [sample(-1.28, -1.12) for _ in range(2)]
        bend = sample(-.11, .07) if near_opening else sample(-.26, -.16)
        low, high = center - opening / 2, center + opening / 2
        rectangles[0] = [shift, (5 + high) / 2, .08, (5 - high) / 2]
        rectangles[1] = [shift, (-5 + low) / 2, .08, (low + 5) / 2]
        rectangles[4] = [sample(-2.35, -1.88), sample(1.32, 1.69), sample(.30, .49), sample(.24, .37)]
        station = sample(1.32, 1.51) if near_opening else sample(1.69, 1.91)
        anchor = [station, sample(-1.47, -1.28)]
        axis = [0., 1.]
        start, goal = [left, transverse[0]], [right, transverse[1]]
        protected = [[shift - .8, low], [shift + .8, high]]
        heading = 0.
    else:
        center = sample(1.08, 1.24)
        transverse = [sample(1.05, 1.19) for _ in range(2)]
        bend = sample(-.07, .11) if near_opening else sample(.16, .26)
        low, high = center - opening / 2, center + opening / 2
        rectangles[2] = [(-5 + low) / 2, shift, (low + 5) / 2, .08]
        rectangles[3] = [(5 + high) / 2, shift, (5 - high) / 2, .08]
        rectangles[5] = [sample(-1.66, -1.28), sample(1.60, 2.02), sample(.32, .47), sample(.34, .46)]
        station = sample(-1.58, -1.36) if near_opening else sample(-2.03, -1.82)
        anchor = [sample(1.13, 1.25), station]
        axis = [1., 0.]
        start, goal = [transverse[0], left], [transverse[1], right]
        protected = [[low, shift - .8], [high, shift + .8]]
        heading = math.pi / 2
    if rng.getrandbits(1):
        start, goal = goal, start
        heading -= math.pi
    amplitude = sample(.55, .70)
    omega = .065
    return {
        "layout_id": label,
        "split": split,
        "family": family,
        "draw_index": draw + 1,
        "generator_seed": seed,
        "known": {
            "layout_id": label,
            "known_rectangles": rectangles,
            "known_circles": base["known_circles"],
        },
        "start_xy": start,
        "goal_xy": goal,
        "start_yaw": heading,
        "goal_yaw": heading,
        "coordinate_frame": "body_center",
        "rear_axle_offset_m": .30,
        "reference_bend_m": bend,
        "protected_portal_aabb_xy": protected,
        "actor": {
            "anchor_xy": anchor,
            "axis_xy": axis,
            "radius_m": .10,
            "amplitude_m": amplitude,
            "omega_rad_s": omega,
            "maximum_speed_m_s": amplitude * omega,
        },
    }


def method_order(family_index, draw, condition):
    if condition == "static":
        rotation = (family_index + draw) % 4
        return [CORE[(rotation + position) % 4] for position in (0, 1, 3, 2)]
    # Held-out A uses all ten orders once in each stratum. B reverses A
    # so every pair sees both relative orders on that layout.
    dynamic = (*CORE, AXIS)
    index = (2 * family_index + draw) % 10
    ordered = [dynamic[(index + position) % 5] for position in (0, 1, 4, 2, 3)]
    if (index >= 5) != (condition == "dynamic_B"):
        ordered.reverse()
    return ordered


def generate():
    base = json.loads(BASE_MAP.read_text(encoding="utf-8"))
    layouts, tasks, assignments = [], [], []
    for split, draws in (("development", 2), ("held_out", 10)):
        for draw in range(draws):
            for family_index in range(len(FAMILIES)):
                row = layout(base, split, family_index, draw)
                layouts.append(row)
                label, seed = row["layout_id"], row["generator_seed"]
                # Interleave geometry families and alternate phase order.
                order = CONDITIONS if (draw + family_index) % 2 == 0 else ("dynamic_B", "dynamic_A", "static")
                for condition in order:
                    task_id = f"{label}_{condition}"
                    methods = method_order(family_index, draw, condition)
                    tasks.append({
                        "task_id": task_id,
                        "layout_id": label,
                        "split": split,
                        "condition": condition,
                        "sensor_seed": seed + 300000,
                        "native_clock_origin": 0,
                        "actor_phase_rad": {"static": None, "dynamic_A": math.pi / 2, "dynamic_B": 3 * math.pi / 2}[condition],
                        "method_order": methods,
                    })
                    for position, method in enumerate(methods, 1):
                        assignments.append({
                            "assignment_id": f"{task_id}__{method}",
                            "task_id": task_id,
                            "layout_id": label,
                            "split": split,
                            "method": method,
                            "order": position,
                            "classification": "unexecuted",
                        })
    return layouts, tasks, assignments


def main():
    assert os.sched_getaffinity(0) == {5}
    assert not OUT.exists()
    inputs = ("REGISTRATION.json", "TASKS.json", "ASSIGNMENTS.json", "CPU_BATCH_PLAN.json")
    assert not any((HERE / name).exists() for name in inputs)
    layouts, tasks, assignments = generate()
    assert (len(layouts), len(tasks), len(assignments)) == (48, 144, 672)
    OUT.mkdir(exist_ok=False)
    write_json(HERE / "REGISTRATION.json", {
        "id": "V2852-offline-confirmation-redesign-20261207",
        "status": "DESIGN_ONLY_USER_NO_VEHICLES",
        "counts": COUNTS,
        "reference_rule": "2001 samples of a rear-axle smoothstep plus sin(pi*t)^2 curve, with continuous bounds",
        "geometry_rejection_policy": "retain candidate and all unexecuted rows",
        "vehicle_execution_authorized": False,
        "layouts": layouts,
    })
    write_json(HERE / "TASKS.json", {"tasks": tasks})
    write_json(HERE / "ASSIGNMENTS.json", {"assignments": assignments})
    write_json(HERE / "CPU_BATCH_PLAN.json", {
        "status": "DESIGN_ONLY_USER_NO_VEHICLES",
        "cores": {
            "2": "reserved; after vehicle authorization, one isolated vehicle, model, solver, replay or audit child at a time with both Phase locks",
            "4": "pure geometry and public reference",
            "5": "registration, scheduling, source identity, Git and Release verification",
            "6": "prospective statistics, ledger, results and paper",
        },
        "parallelism": [
            "Geometry and ledger/power checks run in parallel. Source and paper preparation can overlap future serial vehicle work.",
            "CPU5 prepares the next arm and verifies completed evidence while CPU2 works; no new layout block before the prior block has terminal, ownership and readback receipts.",
            "Stage resources are excluded. CPU2 jobs stay single core with native thread and affinity guards.",
        ],
        "entry": [
            "Keep REVIEW_PENDING. Current user instruction authorizes offline preparation only.",
            "G0 input geometry and locked statistical design, followed by G1 actual runtime dependency and interface freeze, G2 public capability, and G3 closed development blocks before holdout.",
            "After user authorizes vehicle work, use one absolute cutoff per block and one claim per assignment. No automatic rerun, replacement, extension or duplicate queue.",
        ],
        "qualification_fixtures": [
            {"layout_id": "D101", "condition": "static", "purpose": "straight initial path prefix and stop", "method_count": 4},
            {"layout_id": "D202", "condition": "static", "purpose": "curved public reference prefix and stop", "method_count": 4},
            {"layout_id": "D101", "condition": "dynamic_A", "purpose": "horizontal route crossing and time/frame contract", "method_count": 5},
            {"layout_id": "D301", "condition": "dynamic_A", "purpose": "vertical route crossing and time/frame contract", "method_count": 5},
        ],
        "qualification_cpu2_cap_s": 18 * ARM_CAP_S,
        "per_arm_cpu2_cap_s": ARM_CAP_S,
        "per_arm_transport_cap_s": TRANSPORT_PER_ARM_CAP_S,
        "serial_cpu2_max_s": len(assignments) * ARM_CAP_S,
        "transport_allowance_max_s": len(assignments) * TRANSPORT_PER_ARM_CAP_S,
        "cache_bytes_per_active_block": 2 * 1024**3,
        "batches": [
            {
                "batch_id": "V2852-layout-" + row["layout_id"],
                "layout_id": row["layout_id"],
                "split": row["split"],
                "assignment_ids": [entry["assignment_id"] for entry in assignments if entry["layout_id"] == row["layout_id"]],
                "cpu2_cap_s": 14 * ARM_CAP_S,
                "absolute_wall_cap_s": 14 * (ARM_CAP_S + TRANSPORT_PER_ARM_CAP_S),
            }
            for row in layouts
        ],
    })
    write_json(OUT / "ENTRY.json", {
        "new_vehicle_steps": 0,
        "new_model_initializations": 0,
        "new_native_queries": 0,
        "new_solver_calls": 0,
        "new_replay_steps": 0,
        "queue_once_created": False,
        "user_no_vehicle_hold": True,
    })
    print(json.dumps(COUNTS))


if __name__ == "__main__":
    main()
