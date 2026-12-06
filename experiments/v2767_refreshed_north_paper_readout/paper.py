"""Render the new manuscript section and evidence inventory from sealed data."""
from collections import Counter


DISPOSITIONS = {
    "strict_arrival": "Strict arrival",
    "safety_refusal": "Safety refusal",
    "other_nonarrival": "Bounded nonarrival",
    "technical_censor": "Technical censor",
    "unexecuted": "Unexecuted",
}
TERMINAL = ("strict_arrival", "safety_refusal", "other_nonarrival")


def counts(arms):
    observed = Counter(row["classification"] for row in arms.values())
    assert set(observed) <= set(DISPOSITIONS) and sum(observed.values()) == 5
    return {name: observed[name] for name in DISPOSITIONS}


def outcome_table(arms, order):
    lines = ["| Method | Outcome | New motion steps | New wait steps | Stopped distance (m) | Reused / live replies |",
             "|---|---|---:|---:|---:|---:|"]
    for label in order:
        row = arms[label]
        outcome = row["classification"]
        values = "— | — | — | —"
        if outcome in TERMINAL:
            values = (f"{row['movement_native']:,} | {500 * row['causal_wait_blocks']:,} | {row['terminal_distance_m']:.3f} | "
                      f"{row['reused_root_replies']} / {row['new_live_calls']}")
        lines.append(f"| {row['method']} | {DISPOSITIONS[outcome]} | {values} |")
    return lines


def revised(original, data, order):
    old_link = "[Speed-selection outcomes and reproduction inventory](CERTIFIED_SPEED_DEVELOPMENT_20261207.md)"
    closing = "\n## 7. Discussion\n"
    assert original.count(old_link) == original.count(closing) == original.count("Sections 6.8–6.10") == 1
    assert "### 6.12 " not in original
    original = original.replace("Sections 6.8–6.10", "Sections 6.8–6.12", 1)
    original = original.replace(old_link, old_link + " · [Matched admission evidence](SPEED_ADMISSION_EVIDENCE_20261207.md)", 1)
    count = counts(data["arms"])
    witness = data["witness"]
    lines = [
        "### 6.12 Continuation after stationary observation refresh", "",
        "In the north offset positive phase, the original stopped-root screen at native step 6,100 yielded no eligible "
        "forward request. Its certified stationary brake allowed 2,200 additional steps with zero forward and yaw "
        "requests. Independent audit reconstructed all 440 added lidar packets and verified the original safety reserve. "
        "At step 8,300, full RP-CCR, RPP, DWA and MPPI each had an eligible forward request. Axis-only RP-CCR rejected "
        f"the same native reply considered by the full arm. The shared {witness['duration']}-step request had "
        f"actor clearance bounds of {witness['full_m']:.6f} m and {witness['axis_m']:.6f} m, respectively, "
        "on opposite sides of the original 0.24353421020226934 m prediction floor.", "",
        "The protocol required each arm to reproduce the same measured prefix through step 8,300 and check its archived first reply "
        "against the frozen root and initial brake proof. At later roots each arm used live native replies and its own causal "
        "measurements. The original physical, actuator, contact, self and full-brake gates applied throughout. "
        "Each recorded continuation was subject to exact full-state replay and independent causal and reserve audit.", "",
        f"The five development slots yielded {count['strict_arrival']} strict arrivals, {count['safety_refusal']} safety refusals, "
        f"{count['other_nonarrival']} bounded nonarrivals, {count['technical_censor']} technical censors and "
        f"{count['unexecuted']} unexecuted slots.", "", *outcome_table(data["arms"], order), "",
        "![Measured distance and clearance after the refreshed common root](figures/north_offset_refreshed_root.svg)", "",
        "**Figure 13.** The time origin is the shared refreshed state. Dashed traces are the final 2,200-step brake. "
        "Circles indicate strict arrival, squares safety refusal and diamonds bounded nonarrival. Only independently "
        "verified terminal tapes are drawn. Strict arrival also requires the original heading and stopped-speed conditions.", "",
        "The continuation was registered after observing the initial screen on this known layout and phase. These results "
        "describe performance conditional on the tested intervention and shared history. Nominal movement-step differences "
        "are measured in simulation. [Refreshed-root evidence and reproduction inventory](REFRESHED_ROOT_REPRODUCIBILITY_20261207.md)",
        "",
    ]
    return original.replace(closing, "\n" + "\n".join(lines) + closing, 1)


def reproduction(data, order):
    lines = ["# Reproducing the north offset refreshed-root comparison", "",
             "All five methods share the archived phase, measured 8,300-step prefix, public map, signed route, "
             "noise stream, original footprint and controller clock of 0.01 s per native step. Each method acquired "
             "its own causal lidar after the shared prefix. The final 2,200-step brake, prediction "
             "floor 0.24353421020226934 m and physical floor 0.15 m were inherited.", "",
             "| Input or result | Verified Release |",
             "|---|---|"]
    for label, receipt in data["archives"].items():
        lines.append(f"| {label} | [Verified archive]({receipt['release']}) |")
    lines += ["", f"The frozen continuation source commit is `{data['source_commit']}`. The continuation ledger "
              "identifies outcome and archive for every assignment. V2761 executed and physically audited the stationary "
              "refresh before a causal audit import failure. V2764 recovered that independent causal audit and halted "
              "during proposer startup. V2765 completed the first endpoint queries. Preserve both original failure "
              "records and the V2761 and V2765 anchors.", "", *outcome_table(data["arms"], order), "",
              "| Method | Recorded steps | Exact replay steps | Minimum physical clearance (m) | Causal reserve (m) |",
              "|---|---:|---:|---:|---:|"]
    for label in order:
        row = data["arms"][label]
        if row["classification"] in TERMINAL:
            audit = data["audits"][label]
            lines.append(f"| {row['method']} | {row['physical_steps']:,} | {audit['replay_native']:,} | "
                         f"{row['minimum_clearance_m']:.6f} | {audit['minimum_physical_reserve_m']:.6f} |")
        else:
            lines.append(f"| {row['method']} | — | — | — | — |")
    lines += ["", "Start with the source manifest, `ASSIGNMENTS.json` and the independently read Release index. "
              "Validate the compressed archive, block and member hashes. Reuse the original native replies, and match "
              "the archived first root observation and brake proof before checking the subsequent decision log. "
              "The measured `NATIVE_TRACE.npz`, `REPLAY.json` and both independent audits bind each terminal scope.", "",
              "[Standard archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)"]
    return "\n".join(lines) + "\n"
