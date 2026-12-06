"""Summarize paired outcomes and produce the reproduction inventory."""
from collections import Counter

from dispatch import METHODS, TITLES


LABELS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
          "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor",
          "unexecuted": "Unexecuted"}
AUDITED = frozenset(("strict_arrival", "safety_refusal", "other_nonarrival"))


def counts(rows):
    present = Counter(row["classification"] for method_rows in rows.values() for row in method_rows.values())
    return {status: present[status] for status in LABELS}


def contrasts(rows):
    paired = {}
    for method in METHODS[1:]:
        tally = Counter()
        for case in TITLES:
            full = rows[case]["RP-CCR"]["classification"]
            baseline = rows[case][method]["classification"]
            if {full, baseline} <= AUDITED:
                tally[(full == "strict_arrival", baseline == "strict_arrival")] += 1
            else:
                tally["unavailable"] += 1
        paired[method] = [tally[key] for key in ((True, False), (False, True), (True, True), (False, False), "unavailable")]
    return paired


def render(data):
    lines = ["### 6.15 Static offset-opening pairs with a shorter commitment", "",
             "The four registered opening layouts used the same measured reset, noisy first lidar packet, "
             "public route and goal within each map. The original bank allowed up to 3,400 motion steps per "
             "commitment. The follow-up capped each method at 1,600 steps and kept the original full "
             "2,200-step brake, physical and prediction thresholds, method-specific query limits and separate "
             "physical and causal audits. The V2789 setup failed before any child ran. V2790 executed its "
             "unused shorter-bank assignments under the original deadline.", "",
             "| Commitment bank | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |",
             "|---|---:|---:|---:|---:|---:|"]
    for label, rows in (("Original", data["longer"]), ("1,600-step cap", data["shorter"])):
        lines.append("| " + label + " | " + " | ".join(str(n) for n in counts(rows).values()) + " |")
    lines.extend(["", "The original south DWA run completed braking and replayed 14,585 steps exactly. "
                   "Its causal audit recorded a minimum reserve of −0.000661 m during the 2,100-step segment "
                   "starting at step 10,200 and the original arm remains a technical censor. A saved-input "
                   "screen admitted the 1,600-step prediction with a complete brake and recorded positive "
                   "reserve on the measured movement prefix. The shorter-bank trajectories use their own "
                   "physical executions.", "",
                   "| Baseline | RP-CCR only arrived | Baseline only arrived | Both arrived | Neither arrived | Pair unavailable |",
                   "|---|---:|---:|---:|---:|---:|"])
    for method, row in contrasts(data["shorter"]).items():
        lines.append(f"| {method} | " + " | ".join(map(str, row)) + " |")
    lines.extend(["", "![Stopped distance for the four static opening comparisons](figures/static_offset_opening_pairs.svg)", "",
                  "**Figure 16.** Measured stopped distances for audited shorter-bank arms. The dashed line marks the "
                  "0.45 m goal-distance component. Strict arrival also requires the registered heading, stopped-speed "
                  "and audit gates. All four layouts were used in development. The method counts describe the "
                  "declared systems on these fixed maps. [Static comparison reproduction inventory](STATIC_OPENING_PAIRS_REPRODUCIBILITY_20261207.md)", ""])
    return "\n".join(lines)


def inventory(data):
    lines = ["# Static opening comparisons and reproduction inventory", "",
             "The V2787 and V2790 outcome ledgers retain their 16 slots. V2790 uses the physical opportunities "
             "from V2789 after its zero-step setup failure. The layouts, first measured packets, public grids "
             "and terminal goals are the original registered inputs.", "",
             "| Scope | Git | Independent Release |", "|---|---|---|"]
    for label, evidence in data["archives"].items():
        lines.append(f"| {label} | `{evidence['commit'][:9]}` | [Verified archive]({evidence['release']}) |")
    for heading, group in (("Original bank", "longer"), ("1,600-step cap", "shorter")):
        lines.extend(["", f"## {heading}", "", "| Layout | Method | Outcome | Motion steps | Stopped distance (m) | Heading error (rad) | Exact replay steps |",
                      "|---|---|---|---:|---:|---:|---:|"])
        for case, title in TITLES.items():
            for method in METHODS:
                row = data[group][case][method]
                status = LABELS[row["classification"]]
                values = (f"{row['motion_native']:,} | {row['terminal_distance_m']:.6f} | {row['terminal_heading_rad']:.6f} | "
                          f"{row['physical_steps']:,}" if row["classification"] in AUDITED else "— | — | — | —")
                lines.append(f"| {title} | {method} | {status} | {values} |")
    lines.extend(["", "Run each comparison with the archived source readback and its matching static public grid. "
                  "The raw arm archive includes input measurements, decisions, native replies, full replay and "
                  "independent audit records. Preserve the original failed DWA span and all unavailable outcomes.", ""])
    return "\n".join(lines)
