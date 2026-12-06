"""Write evidence-bounded results for the west and south measured stops."""
from collections import Counter


DISPOSITIONS = {
    "strict_arrival": "Strict arrival",
    "safety_refusal": "Safety refusal",
    "other_nonarrival": "Bounded nonarrival",
    "technical_censor": "Technical censor",
    "unexecuted": "Unexecuted",
}
TERMINAL = ("strict_arrival", "safety_refusal", "other_nonarrival")


def outcome_table(arms, order):
    rows = ["| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Reused / live replies |",
            "|---|---|---:|---:|---:|---:|"]
    for label in order:
        arm = arms[label]
        event = arm["classification"]
        values = "— | — | — | —"
        if event in TERMINAL:
            values = (f"{arm['movement_native']:,} | {arm['causal_wait_blocks'] * 500:,} | "
                      f"{arm['terminal_distance_m']:.3f} | {arm['reused_root_replies']} / {arm['new_live_calls']}")
        rows.append(f"| {arm['method']} | {DISPOSITIONS[event]} | {values} |")
    return rows


def counts(arms):
    statuses = Counter(row["classification"] for row in arms.values())
    assert set(statuses) <= set(DISPOSITIONS) and sum(statuses.values()) == 5
    return dict.fromkeys(DISPOSITIONS, 0) | dict(statuses)


def describe_match(matched):
    if matched is None:
        return []
    common = matched["exact_common_native"]
    difference = matched["first_realized_control_difference_native"]
    match = (f"The equal-budget RP-CCR arms share {common:,} exact recorded samples and "
             f"{matched['matched_candidates']} identical-input candidate requests.")
    if difference is not None:
        match += f" Their first realized control difference is at step {difference:,}."
    lines = [match]
    changes = matched["different_admission"]
    if changes:
        first = changes[0]
        a, b = first["actor_lower_m"]
        lines.append(f"At step {first['native']:,}, the same {first['motion_native']:,}-step request produced actor "
                     f"clearance bounds of {a:.6f} m for full RP-CCR and {b:.6f} m for axis-only. "
                     f"The audit found {len(changes)} admission changes over the matched candidate set.")
    else:
        lines.append("All matched requests have the same admission disposition.")
    return [" ".join(lines), ""]


def south_paragraph(south):
    text = ("At the independently archived south positive stop, the original two forecasts admitted the same "
            "2,200-step standalone brake and the four native interfaces yielded no eligible forward request. "
            "The single zero-speed refresh added 2,200 steps. All 8,300 recorded steps replayed exactly and the "
            "minimum physical clearance was 0.303 m.")
    if south["exit"] != 0:
        return text + " The separately recorded causal audit and endpoint screen have a technical disposition."
    audit = south["audit"]
    ready = ", ".join(south["eligible"])
    text += (f" The recovered independent causal audit reproduced {audit['new_lidar_packets']} added lidar packets. "
             f"At the refreshed endpoint the original interface screen made {south['queries']} native calls.")
    if ready:
        text += " Eligible requests were observed for " + ready + "."
    else:
        text += " The screen yielded no eligible forward request."
    if south["technical_censors"]:
        text += " Technical dispositions are retained for " + ", ".join(south["technical_censors"]) + "."
    return text


def revision(original, data, matched, order):
    discussion = "\n## 7. Discussion\n"
    assert original.count(discussion) == original.count("Sections 6.8–6.12") == 1
    assert "### 6.13 " not in original
    original = original.replace("Sections 6.8–6.12", "Sections 6.8–6.13", 1)
    statuses = counts(data["arms"])
    descriptions = ("strict arrival", "safety refusal", "bounded nonarrival", "technical censor", "unexecuted slot")
    fields = [f"{count} {label}{'s' if count != 1 else ''}" for label, count in zip(descriptions, statuses.values())]
    sections = [
        "### 6.13 West stop continuation and south refresh transfer", "",
        "At the west negative stop, the original forecasts admitted the standalone brake. The initial screen found "
        "one 80-step eligible MPPI request. The five arms were assigned the original measured 6,025-step prefix and first "
        "native replies. The registered policy allowed up to four 500-step stationary waits before first motion, "
        "provided a full brake certificate was available. The west continuation used no added shared refresh.", "",
        "The west ledger contains " + ", ".join(fields[:-1]) + " and " + fields[-1] + ".", "",
        *outcome_table(data["arms"], order), "", *describe_match(matched),
        "![Measured distance and clearance after the west common stop](figures/west_negative_stop_continuation.svg)", "",
        "**Figure 14.** Solid traces show measured continuation and any initial waits. Dashed traces show the final "
        "2,200-step brake. Circles denote strict arrival, squares safety refusal and diamonds bounded nonarrival. "
        "A position pass requires the remaining original heading and stopped-speed checks for strict arrival.", "",
        south_paragraph(data["south"]), "",
        "The west and south results apply to their registered development stops. The shared stationary intervention "
        "at south advances actor time and changes causal observation history together. "
        "[West and south reproduction inventory](WEST_SOUTH_STOP_REPRODUCIBILITY_20261207.md)", "",
    ]
    return original.replace(discussion, "\n" + "\n".join(sections) + discussion, 1)


def inventory(data, matched, order):
    lines = ["# Reproducing the west and south stopped-root comparisons", "",
             "Rebuild the west negative root from the sealed 6,025-step tape and the south positive root from "
             "the sealed 6,100-step tape. Use the respective phase and original axis projections. The west arms "
             "share the archived current observation and first native replies. Later decisions use the arm's own "
             "causal measurement. Keep the 0.15 m physical and 0.24353421020226934 m prediction floors, full "
             "2,200-step brake and actuator, root, contact and self checks.", "",
             "| Artifact | Git commit | Independent Release |",
             "|---|---|---|"]
    for label, receipt in data["archives"].items():
        lines.append(f"| {label} | `{receipt['commit'][:9]}` | [Verified archive]({receipt['release']}) |")
    lines.extend(("", *outcome_table(data["arms"], order), "", *describe_match(matched),
                  "The original south V2773 physical refresh completed before an import failure in the separate "
                  "causal audit. Its original physical audit uses an inherited north-offset label. The sealed task, "
                  "phase and source manifest identify the south tape. V2775 uses that exact tape and the original "
                  "south brake authority. Preserve both dispositions and the original two-root screening ledger.", "",
                  "For each west tape, compare the Release index to the source and terminal hashes, verify the full-state "
                  "replay, then reconstruct the native-reply consumption and original causal and clearance audit.", "",
                  "[Archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)"))
    return "\n".join(lines) + "\n"
