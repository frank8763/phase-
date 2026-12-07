"""Calculate layout-paired summaries for the registered V2852 design."""

from collections import Counter, defaultdict
from fractions import Fraction
import math
import random


FOCAL = "RP-CCR"
AXIS = "RP-CCR-AXIS"
PHASES = ("dynamic_A", "dynamic_B")
VALID_OUTCOMES = {"strict_arrival", "safety_refusal", "bounded_nonarrival"}


def index(items, key):
    result = {item[key]: item for item in items}
    if len(result) != len(items):
        raise ValueError(f"Duplicate {key}")
    return result


def sign_p(wins, losses):
    n = wins + losses
    tail = sum(math.comb(n, i) for i in range(min(wins, losses) + 1))
    return min(Fraction(1), Fraction(2 * tail, 2**n))


def holm(raw):
    ordered = sorted(raw, key=raw.__getitem__)
    adjusted = {}
    running = Fraction(0)
    for i, method in enumerate(ordered):
        running = max(running, min(Fraction(1), raw[method] * (len(ordered) - i)))
        adjusted[method] = running
    return adjusted


def quantile(sorted_samples, p):
    position = p * (len(sorted_samples) - 1)
    i = math.floor(position)
    j = math.ceil(position)
    return sorted_samples[i] + (position - i) * (sorted_samples[j] - sorted_samples[i])


def intervals(layout_groups, effects, methods):
    """Use the same layout draws for every contrast, preserving each stratum."""
    rng = random.Random(28521206)
    samples = {method: [] for method in methods}
    n = sum(map(len, layout_groups))
    for _ in range(20_000):
        drawn = [group[rng.randrange(len(group))] for group in layout_groups for _ in group]
        for method in methods:
            samples[method].append(sum(effects[method][layout] for layout in drawn) / n)
    result = {}
    for method, values in samples.items():
        values.sort()
        result[method] = {}
        for name, alpha in (("nominal_95", .05), ("bonferroni", .05 / len(methods))):
            result[method][name] = [quantile(values, alpha / 2), quantile(values, 1 - alpha / 2)]
    return result


def contrast(groups, arms, conditions, comparator):
    """Retain partial-arm information when bounding the complete-layout mean."""
    effects, details = {}, []
    total_lower = total_upper = 0.
    for group in groups:
        for layout in group:
            focal = [arms[layout, condition, FOCAL] for condition in conditions]
            other = [arms[layout, condition, comparator] for condition in conditions]
            lower = (sum(value == 1 for value in focal) - sum(value != 0 for value in other)) / len(conditions)
            upper = (sum(value != 0 for value in focal) - sum(value == 1 for value in other)) / len(conditions)
            effect = None
            if None not in focal + other:
                effect = lower
                effects[layout] = effect
            total_lower += lower
            total_upper += upper
            details.append({"layout_id": layout, "focal": focal, "comparator": other, "difference": effect})
    n = sum(map(len, groups))
    values = list(effects.values())
    return effects, {
        "registered_layouts": n,
        "complete_paired_layouts": len(values),
        "mean_among_complete_pairs": sum(values) / len(values) if values else None,
        "all_layout_identification_bounds": [total_lower / n, total_upper / n],
        "wins": sum(value > 0 for value in values),
        "losses": sum(value < 0 for value in values),
        "ties": values.count(0.),
        "layout_pairs": details,
    }


def analyze(layouts, tasks, assignments, results, plan):
    registered = index(assignments, "assignment_id")
    observations = index(results, "assignment_id")
    if registered.keys() != observations.keys():
        raise ValueError("The outcome ledger must contain every registered assignment exactly once")
    tasks = index(tasks, "task_id")
    layouts = index(layouts, "layout_id")
    methods = plan["paired_primary_comparators"]
    outcomes = plan["outcomes"]
    groups = defaultdict(dict)
    for layout_id, layout in layouts.items():
        groups[layout["split"]].setdefault(layout["family"], []).append(layout_id)
    held = [sorted(samples) for _, samples in sorted(groups["held_out"].items())]
    size = plan["heldout_layouts_per_stratum"]
    if len(held) * size != plan["primary_heldout_layouts"] or any(len(group) != size for group in held):
        raise ValueError("Held-out stratum sizes changed")
    counts = defaultdict(Counter)
    arms = {}
    for assignment_id, entry in registered.items():
        task = tasks[entry["task_id"]]
        condition, layout_id, method = task["condition"], task["layout_id"], entry["method"]
        layout = layouts[layout_id]
        if entry["layout_id"] != layout_id or entry["split"] != task["split"] or task["split"] != layout["split"]:
            raise ValueError("Assignment metadata mismatch")
        result = observations[assignment_id]
        classification = result["classification"]
        audited = result["independent_audit_complete"]
        if classification not in outcomes or type(audited) is not bool:
            raise ValueError(f"Invalid outcome record for {assignment_id}")
        if classification in VALID_OUTCOMES and not audited:
            raise ValueError(f"Unaudited valid outcome for {assignment_id}")
        key = (layout_id, condition, method)
        if key in arms:
            raise ValueError(f"Duplicate method in task {key}")
        arms[key] = int(classification == "strict_arrival") if classification in VALID_OUTCOMES else None
        counts[(layout["split"], layout["family"], condition, method)][classification] += 1

    counter_rows = [
        dict(zip(("split", "stratum", "condition", "method"), key), counts={item: count[item] for item in outcomes})
        for key, count in sorted(counts.items())
    ]
    unknown = sum(
        arms[layout, condition, method] is None
        for group in held for layout in group for condition in PHASES for method in (FOCAL, *methods)
    )
    effects, primary, static = {}, {}, {}
    for method in methods:
        effects[method], primary[method] = contrast(held, arms, PHASES, method)
        _, static[method] = contrast(held, arms, ("static",), method)
    _, axis = contrast(held, arms, PHASES, AXIS)
    if unknown == 0:
        test = plan["distribution_free_primary_test"]
        p_values = {method: sign_p(row["wins"], row["losses"]) for method, row in primary.items()}
        adjusted = holm(p_values)
        bootstrap = intervals(held, effects, methods)
        for method, row in primary.items():
            row.update(
                p_exact_two_sided=float(p_values[method]),
                p_holm_adjusted=float(adjusted[method]),
                mean_percentile_intervals=bootstrap[method],
                directional_criterion_met=(adjusted[method] <= Fraction(str(test["family_alpha"]))
                                           and row["wins"] > row["losses"]),
                practical_mean_criterion_met=(bootstrap[method]["bonferroni"][0]
                                              >= test["practical_mean_gain_threshold"]),
            )
    return {
        "registered_assignment_count": len(registered),
        "registered_primary_arms": sum(map(len, held)) * len(PHASES) * (len(methods) + 1),
        "unknown_primary_arms": unknown,
        "confirmatory_tests_performed": unknown == 0,
        "primary": primary,
        "secondary_static": static,
        "secondary_axis_ablation": axis,
        "dispositions": counter_rows,
    }
