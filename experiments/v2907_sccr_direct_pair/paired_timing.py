"""Summarize first applied control times on the registered V2907 task pairs."""

import math
from statistics import mean

from experiments.v2856_confirmation_analysis_dry_run.analysis import PHASES, index, quantile
from experiments.v2907_sccr_direct_pair.metrics import LIMIT_NS, METHODS, arrival
from experiments.v2907_sccr_direct_pair.timing_accounting import STAGES


LIMIT_SECONDS = LIMIT_NS / 1e9


def recorded_response(result):
    trace = result.get("reaction")
    if trace is None or trace["endpoint"] is None:
        return None, False
    endpoint = trace["endpoint"]
    observed = endpoint["observed"]
    seconds = endpoint["restricted_seconds"]
    tick = endpoint["applied_native_tick"]
    if type(observed) is not bool or result["classification"] == "unexecuted":
        raise ValueError("Invalid recorded response status")
    if observed:
        if (type(seconds) not in (int, float) or not math.isfinite(seconds) or not 0. <= seconds <= LIMIT_SECONDS
                or type(tick) is not int or tick < 2200):
            raise ValueError("Invalid first applied command endpoint")
    elif (tick is not None or (seconds is not None and
                               (seconds != LIMIT_SECONDS or result["classification"] == "technical_censor"))):
        raise ValueError("Only a completed observation window can count as no response by 60 seconds")
    return seconds, observed


def summarize(layouts, responses, accounting, conditions):
    keys = [(layout, condition) for layout in layouts for condition in conditions]
    trials = {key: [responses[(*key, method)] for method in METHODS] for key in keys}
    restricted = {key: values[0][0] - values[1][0] for key, values in trials.items()
                  if all(seconds is not None for seconds, _ in values)}
    differences = {layout: mean(restricted[layout, condition] for condition in conditions)
                   for layout in layouts if all((layout, condition) in restricted for condition in conditions)}
    matched = [values for values in trials.values() if all(observed for _, observed in values)]
    per_method = {}
    for i, method in enumerate(METHODS):
        values = [row[i] for row in trials.values()]
        response_times = sorted(row[i][0] for row in matched)
        known = sum(seconds is not None for seconds, _ in values)
        no_response = sum(seconds is not None and not observed for seconds, observed in values)
        elapsed = [accounting[(*key, method)] for key in keys if accounting[(*key, method)] is not None]
        tasks = sorted(row["task_wall_seconds"] for row in elapsed)
        simulations = sorted(row["vehicle_sim_seconds"] for row in elapsed)
        per_method[method] = {
            "registered_tasks": len(values),
            "known_response_windows": known,
            "missing_response_windows": len(values) - known,
            "no_response_by_60_seconds": no_response,
            "no_response_proportion_among_known": no_response / known if known else None,
            "matched_response_median_seconds": quantile(response_times, .5) if matched else None,
            "matched_response_p95_seconds": quantile(response_times, .95) if matched else None,
            "arms_with_audited_time_accounting": len(elapsed),
            "task_wall_median_seconds": quantile(tasks, .5) if tasks else None,
            "task_wall_p95_seconds": quantile(tasks, .95) if tasks else None,
            "simulated_time_median_seconds": quantile(simulations, .5) if simulations else None,
            "clock_stage_totals": {name: {
                "recorded_decisions": sum(row["stages"][name]["recorded_decisions"] for row in elapsed),
                "wall_seconds": sum(row["stages"][name]["wall_seconds"] for row in elapsed),
            } for name in STAGES},
        }
    return {
        "registered_layouts": len(layouts),
        "registered_task_pairs": len(keys),
        "task_pairs_with_both_restricted_times": len(restricted),
        "layouts_with_all_paired_restricted_times": len(differences),
        "rp_ccr_minus_sccr_cp_restricted_mean_seconds": mean(differences.values()) if differences else None,
        "paired_restricted_difference_seconds_by_layout": differences,
        "matched_task_pairs_with_two_observed_responses": len(matched),
        "per_method": per_method,
    }


def analyze_with_timing(registry, results):
    """Use the terminal ledger for arrival and its independently recorded response windows."""
    terminal = index(results, "assignment_id")
    primary = arrival(registry, terminal.values())
    tasks = index(registry["tasks"], "task_id")
    layouts = [row["layout_id"] for row in registry["layouts"]]
    responses = {
        (row["layout_id"], tasks[row["task_id"]]["condition"], row["method"]):
            recorded_response(terminal[row["assignment_id"]])
        for row in registry["assignments"]
    }
    accounting = {
        (row["layout_id"], tasks[row["task_id"]]["condition"], row["method"]):
            terminal[row["assignment_id"]].get("time_accounting")
        for row in registry["assignments"]
    }
    return {
        "arrival": primary,
        "reaction": {
            "dynamic": summarize(layouts, responses, accounting, PHASES),
            "static": summarize(layouts, responses, accounting, ("static",)),
        },
    }
