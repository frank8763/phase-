"""Add the verified outcomes and their reproduction inventory to Section 6.17."""
import os
from pathlib import Path
import shutil

from readout import METHODS, OUT, PHASES, ROOT, read


PAPER = ROOT / "docs/paper_ras/working_20261126"
MANUSCRIPT = PAPER / "MANUSCRIPT.md"
REPRODUCTION = PAPER / "NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md"
FIGURE = PAPER / "figures/north_staggered_dynamic.svg"
LABELS = ("RP-CCR", "RP-CCR (axis only)", "RPP", "DWA", "MPPI")
STATUS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
          "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor",
          "unexecuted": "Unexecuted"}


def outcome_rows(arms):
    for phase in PHASES:
        for method, label in zip(METHODS, LABELS, strict=True):
            row = arms[f"{phase}-{method.lower()}"]
            status = row["classification"]
            metrics = "— | — | —"
            if status not in {"technical_censor", "unexecuted"}:
                metrics = (f"{row['movement_native']:,} | {row['terminal_distance_m']:.6f} | "
                           f"{row['minimum_clearance_m']:.6f}")
            yield f"| {phase.title()} | {label} | {STATUS[status]} | {metrics} |"


def mechanism_rows(data):
    for phase, row in data["mechanism"].items():
        full, axis = row["proposal_calls"]
        full_expanded, axis_expanded = row["expansions"]
        yield (
            f"{phase.title()} phase. The full and axis-only arms share {row['exact_common_native']:,} exact "
            f"vehicle steps, including state, controls, contacts and lidar. Of {row['matched_candidates']} matched "
            f"requests, the actor bound was higher in the full arm for {row['full_bound_higher']}, higher in the "
            f"axis-only arm for {row['axis_bound_higher']} and equal to within 10⁻¹² m for {row['actor_bound_equal']}. "
            f"The arms used {full} and {axis} native calls and {full_expanded:,} and {axis_expanded:,} expansions "
            "respectively under the same ceilings."
        )
        for event in row["different_admission"]:
            full, axis = event["actor_lower_m"]
            admitted = "full arm" if event["admitted"][0] else "axis-only arm"
            yield (f"At step {event['native']:,}, the same {event['motion_native']:,}-step request and full brake "
                   f"gave actor bounds of {full:.6f} and {axis:.6f} m. The {admitted} passed the prediction gate. "
                   f"The comparison at this root holds the measured history, native proposal, requested action and "
                   "predicted vehicle poses and controls fixed.")


def count_sentence(label, counts):
    return label + " yielded " + ", ".join(f"{counts[key]} {name}" for key, name in (
        ("strict_arrival", "strict arrivals"), ("safety_refusal", "safety refusals"),
        ("other_nonarrival", "bounded nonarrivals"), ("technical_censor", "technical censors"),
    )) + f" and {counts['unexecuted']} unexecuted slots."


def main():
    assert os.sched_getaffinity(0) == {6}
    drive = OUT / "drive"
    data = read(drive / "RESULT.json")
    sources = read(OUT / "INPUT_READBACK.json")["releases"]
    rows = data["arms"]
    pairs = data["paired"]
    comparisons = sum(row["four_methods_available"] for row in pairs.values())
    ablations = sum(row["ablation_available"] for row in pairs.values())
    audited = [row for row in rows.values() if "lidar_packets" in row]
    content = [
        "#### Four-method dynamic comparison and RP-CCR forecast ablation", "",
        "The two opposite actor phases on this staggered layout each supplied the same recorded 2,200-step "
        "stationary prefix to RP-CCR, RPP, DWA and MPPI, with one additional axis-only RP-CCR arm per phase. "
        "The arms within each phase shared the signed forward route, public geometry and motion bank. "
        "RP-CCR and its ablation used the same native proposer and work ceilings. The ablation removed the "
        "periodic-history intersection. The common limits were 24 decisions, 24,000 new motion steps, "
        "the 0.243534 m prediction floor, the 0.15 m measured-clearance floor and a 2,200-step brake.", "",
        count_sentence("The eight four-method slots", data["four_method_counts"]) + " "
        + count_sentence("The joined ten-slot ledger", data["counts"]) + f" It contains {comparisons} available "
        f"four-method phase comparisons and {ablations} available RP-CCR phase ablations. The original V2824 "
        "ledger retains one technical censor and nine unexecuted slots. V2825 audited the saved positive "
        "RP-CCR tape, establishing its safety refusal without a new run. V2826 used the original unused slots "
        "under the same cutoff. The geometry, reference and static experiment denominators are unchanged.", "",
        "| Phase | Method | Outcome | Motion steps | Stopped distance (m) | Minimum measured clearance (m) |",
        "|---|---|---|---:|---:|---:|", *outcome_rows(rows), "",
        f"For the {len(audited)} audited arms, the complete brakes and "
        f"{sum(row['physical_steps'] for row in audited):,} replayed vehicle steps passed the physical and causal "
        "checks. Zero bad contacts, actor coverage gaps and actuator errors were recorded. These are development "
        "outcomes from two phases of one geometry.", "",
        "![Stopped outcomes in the two dynamic north staggered phases](figures/north_staggered_dynamic.svg)", "",
        "**Figure 20.** Stopped goal distances by phase and method. Circles mark strict arrivals, squares mark "
        "safety refusals and diamonds mark bounded nonarrivals. The dashed line marks the 0.45 m position "
        "component of the strict goal. Strict arrival also requires the original heading and rest gates.", "",
    ]
    for method, phases in data["arrival_contrasts"].items():
        available = [value for value in phases.values() if value is not None]
        content.extend((f"For the strict-arrival contrast with {method}, RP-CCR alone arrived in "
                        f"{available.count(1)} phases, {method} alone arrived in {available.count(-1)}, "
                        f"the methods had the same arrival status in {available.count(0)}, and "
                        f"{len(phases) - len(available)} phases were unavailable.", ""))
    for paragraph in mechanism_rows(data):
        content.extend((paragraph, ""))
    for phase, pair in pairs.items():
        if pair["ablation_available"]:
            difference = pair["arrival_difference"]
            distance = pair["terminal_distance_reduction_m"]
            content.extend((f"{phase.title()} phase. Full RP-CCR changed the strict-arrival indicator by "
                            f"{difference:+d} relative to axis-only, with a stopped goal-distance reduction "
                            f"by {distance:+.6f} m.", ""))
    content.extend(("The matched clearance comparisons support phase-specific effects of the forecast "
                    "intersection. The two phases share one development layout. The comparison supplies no "
                    "population-level estimate of method superiority. "
                    "[Reproduction inventory](NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md)", ""))

    manuscript = MANUSCRIPT.read_text()
    heading = "## 7. Discussion"
    assert manuscript.count(heading) == 1 and content[0] not in manuscript
    assert not FIGURE.exists()
    reproduction = REPRODUCTION.read_text()
    marker = "## Four-method dynamic comparison and matched RP-CCR ablation"
    assert marker not in reproduction
    inventory = [
        "", marker, "",
        "Use the ten original V2824 assignments. Preserve the V2824 original records and dispositions, "
        "the V2825 audit of the positive RP-CCR tape and the V2826 continued dispositions in the derived ledger.", "",
        "| Record | Git | Independent Release |", "|---|---|---:|",
    ]
    for label, row in sources.items():
        inventory.append(f"| {label} | `{row['commit'][:9]}` | [{row['id']}]({row['url']}) |")
    inventory.extend(("", "Run the bound readout on Phase CPU6 using the saved archives. It compares exact "
                      "state, control, contact and lidar prefixes and measures clearance only at identical "
                      "candidate inputs. [Protocol and figure generator]"
                      "(../../../experiments/v2827_staggered_dynamic_readout/PROTOCOL.md)", ""))
    shutil.copyfile(drive / "NORTH_STAGGERED_DYNAMIC.svg", FIGURE)
    MANUSCRIPT.write_text(manuscript.replace(heading, "\n".join(content) + "\n" + heading))
    REPRODUCTION.write_text(reproduction + "\n".join(inventory))


if __name__ == "__main__":
    main()
