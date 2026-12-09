"""Analyze the measured safety endpoints on the registered V2907 layouts."""

from collections import defaultdict
from statistics import mean

from experiments.v2856_confirmation_analysis_dry_run.analysis import PHASES, contrast, index, intervals, quantile
from experiments.v2907_sccr_direct_pair.metrics import METHODS, VALID_OUTCOMES


COUNTS = (
    "exposure_native_steps", "clearance_observed_native_steps", "contact_observed_native_steps",
    "native_steps_below_measured_floor", "obstacle_contact_events_including_reset",
    "adverse_contact_events_including_reset",
)


def measured(result):
    values = result.get("native")
    audited = result["classification"] in VALID_OUTCOMES
    if audited and result["independent_audit_complete"] is not True:
        raise ValueError("A valid safety outcome requires an independent audit")
    if values is None:
        if audited:
            raise ValueError("An audited outcome lacks native evidence")
        return None
    if audited != (values["retained_stop_verified"] is True):
        raise ValueError("Native evidence and the terminal disposition disagree on the audited stop")
    if values["observed_safety_event"] is False and not audited:
        raise ValueError("A partial tape cannot certify the absence of safety events")
    return values


def uncertainty(groups, effects):
    complete = [[layout for layout in group if layout in effects] for group in groups]
    key = METHODS[1]
    return intervals(complete, {key: effects}, (key,))[key]["nominal_95"] if effects else None


def distributions(samples):
    values = sorted(samples)
    return {
        "observed": len(values),
        "median": quantile(values, .5) if values else None,
        "p95": quantile(values, .95) if values else None,
    }


def summarize_arms(rows):
    available = [values for _, values in rows if values is not None]
    clearance = [row["minimum_observed_native_clearance_m"] for row in available
                 if row["minimum_observed_native_clearance_m"] is not None]
    applied = [row for row in available if row["first_applied_native_tick"] is not None]
    return {
        "registered_arms": len(rows),
        "arms_with_native_evidence": len(available),
        "arms_with_verified_retained_stop": sum(row["retained_stop_verified"] is True for row in available),
        "arms_with_observed_safety_event": sum(row["observed_safety_event"] is True for row in available),
        "arms_with_verified_absence_of_safety_event": sum(row["observed_safety_event"] is False for row in available),
        "minimum_observed_clearance_m": min(clearance, default=None),
        **{field: sum(row[field] for row in available) for field in COUNTS},
        "arms_with_applied_command": len(applied),
        "speed_confirmation_native_ticks": distributions(
            row["vehicle_response"]["confirmed_ticks"] for row in applied if row["vehicle_response"] is not None
        ),
        "speed_threshold_unobserved_after_command": [
            assignment for assignment, row in rows if row is not None
            and row["first_applied_native_tick"] is not None and row["vehicle_response"] is None
        ],
        "applied_command_to_strict_stop_sim_seconds": distributions(
            row["first_command_to_strict_stop_sim_seconds"] for row in applied
            if row["first_command_to_strict_stop_sim_seconds"] is not None
        ),
    }


def summarize(groups, evidence, conditions):
    layouts = [layout for group in groups for layout in group]
    clearance, task_pairs, contact_free = {}, 0, []
    events = {}
    for layout in layouts:
        gaps, all_obstacle_contacts_zero = [], True
        for phase in conditions:
            pair = [evidence[layout, phase, method][1] for method in METHODS]
            for method, row in zip(METHODS, pair, strict=True):
                event = None if row is None else row["observed_safety_event"]
                events[layout, phase, method] = None if event is None else int(event)
            if all(row is not None and row["retained_stop_verified"] is True for row in pair):
                first, second = pair
                gaps.append(first["minimum_observed_native_clearance_m"] - second["minimum_observed_native_clearance_m"])
                task_pairs += 1
                all_obstacle_contacts_zero &= all(row["obstacle_contact_events_including_reset"] == 0 for row in pair)
            else:
                all_obstacle_contacts_zero = False
        if len(gaps) == len(conditions):
            clearance[layout] = mean(gaps)
        if all_obstacle_contacts_zero:
            contact_free.append(layout)

    event_effect, event_summary = contrast(groups, events, conditions, METHODS[1])
    # Identical all-zero bootstrap samples cannot bound a previously unseen event.
    # A layout is the independent unit, including both phases and both methods.
    if event_effect and all(events[layout, phase, method] == 0
                            for layout in event_effect for phase in conditions for method in METHODS):
        upper = 1. - .05 ** (1. / len(event_effect))
        event_interval = [-upper, upper]
        event_summary["interval_method"] = "zero_event_layout_bound"
    else:
        event_interval = uncertainty(groups, event_effect)
        event_summary["interval_method"] = "stratified_layout_percentile_bootstrap" if event_interval else None
    event_summary["paired_95"] = event_interval

    per_method = {method: summarize_arms([evidence[layout, phase, method]
                                        for layout in layouts for phase in conditions]) for method in METHODS}
    contact_bounds = None
    if contact_free and all(row["obstacle_contact_events_including_reset"] == 0 for row in per_method.values()):
        contact_bounds = {
            "complete_paired_layouts": len(contact_free),
            "one_sided_95_upper_for_any_obstacle_contact_per_complete_layout": 1. - .05 ** (1. / len(contact_free)),
        }
    return {
        "registered_layouts": len(layouts),
        "registered_task_pairs": len(layouts) * len(conditions),
        "complete_minimum_clearance_task_pairs": task_pairs,
        "complete_minimum_clearance_layout_pairs": len(clearance),
        "rp_ccr_minus_sccr_cp_mean_minimum_clearance_m": mean(clearance.values()) if clearance else None,
        "complete_pair_clearance_stratified_95_m": uncertainty(groups, clearance),
        "rp_ccr_minus_sccr_cp_adverse_event_proportion": event_summary,
        "zero_obstacle_contact_uncertainty": contact_bounds,
        "per_method": per_method,
    }


def analyze_safety(registry, results):
    """Keep all assigned arms and retain known safety events in partial tapes."""
    registered = index(registry["assignments"], "assignment_id")
    observed = index(results, "assignment_id")
    if len(registered) != 96 or registered.keys() != observed.keys():
        raise ValueError("Expected all 96 registered assignment dispositions")
    tasks = index(registry["tasks"], "task_id")
    by_family = defaultdict(list)
    for layout in registry["layouts"]:
        by_family[layout["family"]].append(layout["layout_id"])
    groups = [sorted(layouts) for _, layouts in sorted(by_family.items())]
    if len(groups) != 4 or any(len(group) != 4 for group in groups):
        raise ValueError("V2907 layout strata differ from the registration")
    evidence = {}
    for assignment, row in registered.items():
        task = tasks[row["task_id"]]
        key = (row["layout_id"], task["condition"], row["method"])
        if key in evidence or row["layout_id"] != task["layout_id"] or row["method"] not in METHODS:
            raise ValueError(f"Assignment binding changed for {assignment}")
        evidence[key] = (assignment, measured(observed[assignment]))
    return {"dynamic": summarize(groups, evidence, PHASES),
            "static": summarize(groups, evidence, ("static",))}
