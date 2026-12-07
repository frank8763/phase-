"""Verify V2852's planned batches, comparison order and exact power scenarios."""

from collections import Counter
import hashlib
import json
import math
import os

from build import AXIS, CONDITIONS, CORE, COUNTS, FAMILIES, HERE, OUT, ROOT, generate, write_json
from freeze import digest, read, verify_previous


def tails(n, probability, k):
    return sum(math.comb(n, j) * probability**j * (1 - probability)**(n - j) for j in range(k, n + 1))


def per_contrast_power(layouts, tie_rate, win_rate, alpha):
    weighted_power = 0.
    for n in range(1, layouts + 1):
        critical = next((k for k in range(n // 2 + 1, n + 1) if 2 * tails(n, .5, k) <= alpha), None)
        if critical is None:
            continue
        chance_n = math.comb(layouts, n) * (1 - tie_rate)**n * tie_rate**(layouts - n)
        # Include rejection in either direction for the registered two-sided test.
        power = tails(n, win_rate, critical) + tails(n, 1 - win_rate, critical)
        weighted_power += chance_n * power
    return weighted_power


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def main():
    assert os.sched_getaffinity(0) == {6}
    for path, expected in read(HERE / "FREEZE_MANIFEST.json")["files"].items():
        assert digest(ROOT / path) == expected, path
    previous_count = verify_previous()
    registered = read(HERE / "REGISTRATION.json")
    layouts = registered["layouts"]
    tasks = read(HERE / "TASKS.json")["tasks"]
    rows = read(HERE / "ASSIGNMENTS.json")["assignments"]
    cpu = read(HERE / "CPU_BATCH_PLAN.json")
    analysis = read(HERE / "ANALYSIS_PLAN.json")
    assert (layouts, tasks, rows) == generate()
    assert registered["counts"] == COUNTS and not registered["vehicle_execution_authorized"]
    assert len({row["generator_seed"] for row in layouts}) == len(layouts) == 48
    fingerprints = {
        canonical_hash([layout["known"]["known_rectangles"], layout["known"]["known_circles"]])
        for layout in layouts
    }
    assert len(fingerprints) == 48
    assert Counter((row["split"], row["family"]) for row in layouts) == {
        (split, family): size for split, size in (("development", 2), ("held_out", 10)) for family in FAMILIES
    }
    assert len({task["task_id"] for task in tasks}) == len(tasks) == 144
    assert len({row["assignment_id"] for row in rows}) == len(rows) == 672
    assert Counter(row["split"] for row in rows) == {"development": 112, "held_out": 560}
    assert Counter(row["classification"] for row in rows) == {"unexecuted": 672}
    for layout in layouts:
        paired = {task["condition"]: task for task in tasks if task["layout_id"] == layout["layout_id"]}
        assert set(paired) == set(CONDITIONS)
        assert len({task["sensor_seed"] for task in paired.values()}) == 1
        assert paired["dynamic_B"]["method_order"] == list(reversed(paired["dynamic_A"]["method_order"]))
        for condition, task in paired.items():
            expected = set(CORE if condition == "static" else (*CORE, AXIS))
            observed = [row["method"] for row in rows if row["task_id"] == task["task_id"]]
            assert observed == task["method_order"] and set(observed) == expected
            assert len(observed) == len(expected)
    for condition in CONDITIONS:
        heldout_tasks = [task for task in tasks if task["condition"] == condition and task["split"] == "held_out"]
        methods = CORE if condition == "static" else (*CORE, AXIS)
        positions = Counter((method, i) for task in heldout_tasks for i, method in enumerate(task["method_order"]))
        assert positions == {(method, i): 40 // len(methods) for method in methods for i in range(len(methods))}

    ordered_ids = [assignment_id for batch in cpu["batches"] for assignment_id in batch["assignment_ids"]]
    assert ordered_ids == [row["assignment_id"] for row in rows]
    assert all(len(batch["assignment_ids"]) == 14 for batch in cpu["batches"])
    assert sum(batch["cpu2_cap_s"] for batch in cpu["batches"]) == cpu["serial_cpu2_max_s"] == len(rows) * 2400
    assert sum(batch["absolute_wall_cap_s"] for batch in cpu["batches"]) == len(rows) * 3000
    assert sum(row["method_count"] for row in cpu["qualification_fixtures"]) * 2400 == cpu["qualification_cpu2_cap_s"]
    assert not (OUT / "QUEUE.once").exists()
    heldout_primary = sum(row["split"] == "held_out" and row["method"] != AXIS
                          and "_dynamic_" in row["task_id"] for row in rows)
    assert heldout_primary == 320 and analysis["primary_heldout_layouts"] == 40

    scenarios = analysis["power_sensitivity"]
    alpha = analysis["distribution_free_primary_test"]["family_alpha"] / len(analysis["paired_primary_comparators"])
    table = [
        {
            "heldout_layouts": n,
            "tie_rate": tie_rate,
            "win_rate_given_non_tie": win_rate,
            "power_one_contrast": per_contrast_power(n, tie_rate, win_rate, alpha),
        }
        for n in scenarios["layout_counts"]
        for tie_rate in scenarios["tie_rates"]
        for win_rate in scenarios["conditional_win_rates"]
    ]
    planning_power = per_contrast_power(40, .25, .80, alpha)
    assert .82 < planning_power < .83
    write_json(OUT / "LEDGER_AUDIT.json", {
        "assignments": len(rows),
        "old_v2850_unexecuted_verified": previous_count,
        "heldout_primary_dynamic_arms": heldout_primary,
        "independent_layout_draws": len(fingerprints),
        "heldout_layouts": 40,
        "all_assigned_outcomes": dict(Counter(row["classification"] for row in rows)),
        "source_execution": "none",
        "capability_cpu2_hours": cpu["qualification_cpu2_cap_s"] / 3600,
        "assignment_cpu2_hard_cap_hours": cpu["serial_cpu2_max_s"] / 3600,
        "scenario_cpu2_hours_at_8_to_15_minutes_per_arm": [len(rows) * minutes / 60 for minutes in (8, 15)],
        "per_contrast_power_first_holm_threshold": alpha,
        "power_scenarios": table,
        "planning_case_power": planning_power,
    })
    print(json.dumps({
        "unique_map_draws": 48,
        "heldout": 40,
        "all_unexecuted": len(rows),
        "old_unexecuted": previous_count,
        "paired_dynamic_primary_arms": heldout_primary,
        "planning_case_power": planning_power,
    }))


if __name__ == "__main__":
    main()
