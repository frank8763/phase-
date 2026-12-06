"""Write the speed comparison from the verified original and new ledgers."""
from collections import Counter


METHODS = ("rp-ccr", "rp-ccr-axis")
PHASES = ("positive", "negative")
VALID = ("strict_arrival", "safety_refusal", "other_nonarrival")
STATUSES = (*VALID, "technical_censor", "unexecuted")
DISPLAY = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal", "other_nonarrival": "Bounded nonarrival",
           "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}


def outcome(data):
    count = Counter(row["classification"] for block in data.values() for row in block["adaptive"].values())
    total = {key: count[key] for key in STATUSES}
    assert sum(total.values()) == 12
    return total


def paired_counts(data):
    comparisons = {name: dict.fromkeys(("full_only", "comparator_only", "both", "neither", "unavailable"), 0)
                   for name in ("adaptive_axis", "original_rpp")}
    for block in data.values():
        for phase in PHASES:
            full = block["adaptive"][f"{phase}-rp-ccr"]["classification"]
            opponents = {
                "adaptive_axis": block["adaptive"][f"{phase}-rp-ccr-axis"]["classification"],
                "original_rpp": block["original"][f"{phase}-rpp"]["classification"],
            }
            for name, other in opponents.items():
                category = "unavailable"
                if full in VALID and other in VALID:
                    arrivals = (full == "strict_arrival", other == "strict_arrival")
                    category = {(True, False): "full_only", (False, True): "comparator_only",
                                (True, True): "both", (False, False): "neither"}[arrivals]
                comparisons[name][category] += 1
    assert all(sum(counts.values()) == 6 for counts in comparisons.values())
    return comparisons


def table(data):
    lines = ["| Layout | Phase | Adaptive arm | Outcome | New motion steps | Terminal distance (m) | Native calls (adaptive / original) | Extra proofs | Faster segments |",
             "|---|---|---|---|---:|---:|---:|---:|---:|"]
    for name, block in data.items():
        for phase in PHASES:
            for method in METHODS:
                row = block["adaptive"][f"{phase}-{method}"]
                result = row["classification"]
                values = "— | — | — | — | —"
                if result in VALID:
                    speed = row["speed_selection"]
                    original_calls = block["original"][f"{phase}-{method}"].get("solver_calls", "—")
                    values = (f"{row['movement_native']} | {row['terminal_distance_m']:.3f} | "
                              f"{row['solver_calls']} / {original_calls} | "
                              f"{speed['additional_certificates_attempted']} | {speed['speed_candidates_executed']}")
                lines.append(f"| {name} | {phase.title()} | {method.upper()} | {DISPLAY[result]} | {values} |")
    return lines


def contrast(left, right):
    if left["classification"] not in VALID or right["classification"] not in VALID:
        return "— | — | —"
    arrival = int(left["classification"] == "strict_arrival") - int(right["classification"] == "strict_arrival")
    motion = "—"
    if left["classification"] == right["classification"] == "strict_arrival":
        motion = f"{right['movement_native'] - left['movement_native']:+d}"
    distance = right["terminal_distance_m"] - left["terminal_distance_m"]
    return f"{arrival:+d} | {motion} | {distance:+.3f}"


def paired_table(data):
    lines = ["| Comparator | Full RP-CCR only | Comparator only | Both | Neither | Unavailable |",
             "|---|---:|---:|---:|---:|---:|"]
    names = {"adaptive_axis": "Adaptive axis-only RP-CCR", "original_rpp": "Original RPP"}
    for key, counts in paired_counts(data).items():
        lines.append(f"| {names[key]} | " + " | ".join(map(str, counts.values())) + " |")
    return lines


def arrival_table(data):
    lines = ["| Layout and phase | Adaptive RP-CCR steps | Original RP-CCR steps | Original RPP steps | Adaptive / original RP-CCR / RPP distance (m) |",
             "|---|---:|---:|---:|---:|"]
    for name, block in data.items():
        for phase in PHASES:
            key = f"{phase}-rp-ccr"
            rows = (block["adaptive"][key], block["original"][key], block["original"][f"{phase}-rpp"])
            if rows[0]["classification"] != "strict_arrival":
                continue
            steps = [f"{row['movement_native']:,}" if row["classification"] == "strict_arrival" else "—" for row in rows]
            distances = [f"{row['terminal_distance_m']:.3f}" if row["classification"] in VALID else "—" for row in rows]
            lines.append(f"| {name}, {phase} | " + " | ".join(steps) + " | " + " / ".join(distances) + " |")
    return lines if len(lines) > 2 else []


def update_manuscript(original, subsection):
    discussion = "\n## 7. Discussion\n"
    assert original.count(discussion) == 1 and "### 6.11 " not in original
    return original.replace(discussion, "\n" + subsection + discussion, 1)


def write_text(data, destinations):
    total = outcome(data)
    arrivals = arrival_table(data)
    main = [
        "### 6.11 Certified speed selection on known layouts", "",
        "The speed-selection rule preserves the admitted 0.08 m/s request and checks one additional 0.10 m/s "
        "alternative at the measured root with the same requested curvature and duration. The faster request is used "
        "only when its complete 2,200-step brake passes the original gates, its predicted progress improves by at "
        "least 0.005 m and any predicted pose goal is preserved. Full and axis-only RP-CCR share the same native "
        "proposer and additional certificate allowance.", "",
        f"The twelve development slots yielded {total['strict_arrival']} strict arrivals, "
        f"{total['safety_refusal']} safety refusals, {total['other_nonarrival']} bounded nonarrivals, "
        f"{total['technical_censor']} technical censors and {total['unexecuted']} unexecuted slots. "
        "The branches reuse the previously measured layouts and initial tapes. The original comparison denominators "
        "remain intact.", "",
        "Strict stopped arrival across the six paired phases is compared below.", "", *paired_table(data), "",
        *(arrivals + [""] if arrivals else []),
        "The step differences describe simulated motion time. The additional proof counts disclose the extra "
        "decision work. The evidence supports a descriptive comparison on these layouts. "
        "[Speed-selection outcomes and reproduction inventory](CERTIFIED_SPEED_DEVELOPMENT_20261207.md)", "",
    ]
    supplement = ["# Certified speed selection in the three development layouts", "",
                  "Each layout contains the original two phases and keeps its verified stationary prefix, route, lidar "
                  "and native proposer. Full and axis-only RP-CCR spend at most one additional complete-brake "
                  "certificate per admitted original request. The original selection is retained when the faster "
                  "option fails a required check.", "", *table(data), "", *paired_table(data), "",
                  "Motion-step reduction compares controller motion after the shared prefix when both arms reached the strict goal. "
                  "Terminal distance is the position component of the strict goal.", "",
                  "| Layout | Phase | Adaptive arm | Comparator | Strict arrival difference | Motion steps reduced | Distance reduced (m) |",
                  "|---|---|---|---|---:|---:|---:|"]
    for name, block in data.items():
        for phase in PHASES:
            for method in METHODS:
                key = f"{phase}-{method}"
                new = block["adaptive"][key]
                supplement.append(f"| {name} | {phase.title()} | {method.upper()} | Original {method.upper()} | "
                                  f"{contrast(new, block['original'][key])} |")
                if method == "rp-ccr":
                    supplement.append(f"| {name} | {phase.title()} | {method.upper()} | Original RPP | "
                                      f"{contrast(new, block['original'][f'{phase}-rpp'])} |")
                    supplement.append(f"| {name} | {phase.title()} | {method.upper()} | Adaptive RP-CCR-AXIS | "
                                      f"{contrast(new, block['adaptive'][f'{phase}-rp-ccr-axis'])} |")
    supplement.extend(("", "## Verified archive inventory", "",
                       "| Layout | Frozen speed source commit | Original comparison | Adaptive comparison |",
                       "|---|---|---|---|"))
    for name, info in destinations.items():
        supplement.append(f"| {name} | {info['source']} | [Original ledger]({info['original']}) | "
                          f"[Speed ledger]({info['adaptive']}) |")
    supplement.extend(("", "For each executed speed arm, retain the original RESULT.json, REPLAY.json, "
                       "TRAJECTORY_AUDIT.json, NATIVE_REPLIES.jsonl, DECISIONS.jsonl and SPEED_SELECTION.json. "
                       "The reconstructed decision log reproduces the additional proof and selection. Recover runtime "
                       "and member hashes using the existing [supplemental reproduction guide](SUPPLEMENTAL_DYNAMIC_REPRODUCIBILITY_20261207.md).",
                       "", "The layouts were available in development. Simulated motion steps describe time in the plant. "
                       "An assessment of real-time operation requires wall-clock measurements under matched workloads."))
    return "\n".join(main), "\n".join(supplement) + "\n"
