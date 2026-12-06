"""Describe the sealed east result with its original assignment denominator."""
from collections import Counter


LABELS = {
    "strict_arrival": "Strict arrival",
    "safety_refusal": "Safety refusal",
    "other_nonarrival": "Bounded nonarrival",
    "technical_censor": "Technical censor",
    "unexecuted": "Unexecuted",
}
TERMINAL = tuple(LABELS)[:3]


def counts(arms):
    observed = Counter(row["classification"] for row in arms.values())
    assert len(arms) == 5 and observed.keys() <= LABELS.keys()
    return {key: observed[key] for key in LABELS}


def section(data, order, inventory):
    labels = counts(data["arms"])
    scope = ", ".join(f"{labels[key]} {label.lower()}" for key, label in LABELS.items())
    witness = data["witness"]
    lines = [
        "### 6.16 East dynamic continuation from a refreshed stop", "",
        "The original east positive stop at step 6,055 admitted a standalone brake. The stationary refresh added "
        "2,200 zero-request steps and 440 causal lidar packets. All 8,255 steps replayed exactly with independent "
        "physical and causal audits. The first endpoint screen stopped before any native query because of an output-path "
        "error. V2797 completed that screen at the same sealed endpoint. All four native methods returned an eligible "
        "forward request. The axis-only RP-CCR arm refused the shared RP-CCR reply.", "",
        "The five registered continuations each reproduced the same measured prefix and bound the saved initial "
        "observation, route cursor, native reply and brake proof. Later decisions used live causal observations "
        "and replies within the registered budgets. The whole vehicle controls, contacts, self-clearance, actuator "
        "tracking, full-state replay and causal reserve were audited for each terminal outcome.", "",
        f"The five conditional slots yielded {scope}.", "",
        "| Method | Outcome | Motion steps | Wait steps | Stopped distance (m) | Heading error (rad) | Reused / live replies |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for name in order:
        row = data["arms"][name]
        status = row["classification"]
        values = "— | — | — | — | —"
        if status in TERMINAL:
            values = (f"{row['movement_native']:,} | {500 * row['causal_wait_blocks']:,} | "
                      f"{row['terminal_distance_m']:.3f} | {row['terminal_heading_error_rad']:.4f} | "
                      f"{row['reused_root_replies']} / {row['new_live_calls']}")
        lines.append(f"| {row['method']} | {LABELS[status]} | {values} |")

    full, rpp = (data["arms"][name] for name in ("rp-ccr", "rpp"))
    lines += [
        "",
        f"The first identical {witness['duration']}-step request had actor clearance bounds of "
        f"{witness['full_m']:.6f} m with periodic history and {witness['axis_m']:.6f} m with axis cells. The request, "
        "predicted controls, pose and static bound matched. Only the periodic-history forecast admitted it "
        "at the 0.243534 m prediction floor.", "",
    ]
    if full["classification"] == "other_nonarrival" and rpp["classification"] == "strict_arrival":
        difference = full["movement_native"] - rpp["movement_native"]
        lines += [
            f"RPP reached the strict goal in {rpp['movement_native']:,} simulated motion steps. Full RP-CCR "
            f"stopped at {full['terminal_distance_m']:.3f} m with {full['terminal_heading_error_rad']:.4f} rad "
            f"heading error, beyond the 0.15 rad limit. RPP used {difference:,} fewer motion steps. "
            "In the north offset refreshed comparison in §6.12, full RP-CCR alone reached the strict goal.", "",
        ]
    return "\n".join([
        *lines,
        "![Measured distance and clearance after the east refreshed stop](figures/east_positive_refreshed_root.svg)", "",
        "**Figure 17.** Measured goal distance and clearance after the shared root. Dashed segments show the "
        "complete 2,200-step brake. The distance threshold is one component of strict arrival. The terminal markers "
        "follow Figure 13.", "",
        "The east comparison was registered after the stopped-root screen on a known layout. Stationary refresh "
        "advances actor time and changes the available observations together. The result supports a local admission "
        "contrast under an equal RP-CCR budget. Overall method ranking remains unresolved. "
        f"[East reproduction inventory]({inventory})", "", "",
    ])


def inventory(data, order):
    lines = [
        "# Reproducing the east dynamic refreshed-root comparison", "",
        "Use the original east positive phase, map, route, noise stream and measured 8,255-step prefix. Validate "
        "the source hashes, original first replies and standalone brake proofs before reproducing any arm. "
        "The original 0.15 m physical floor, 0.24353421020226934 m prediction floor, 24-decision budget, "
        "24,000-step motion budget and final 2,200-step brake apply per arm.", "",
        f"Frozen continuation source commit `{data['source_commit']}`.", "",
        "| Input or result | Git | Independent Release |", "|---|---|---|",
    ]
    for label, receipt in data["archives"].items():
        lines.append(f"| {label} | `{receipt['commit'][:9]}` | [Verified archive]({receipt['release']}) |")
    lines += [
        "", "| Method | Outcome | Exact replay steps | Min. measured clearance (m) | Min. causal reserve (m) |",
        "|---|---|---:|---:|---:|",
    ]
    for name in order:
        row = data["arms"][name]
        status = row["classification"]
        values = "— | — | —"
        if name in data["audits"]:
            audit = data["audits"][name]
            values = (f"{audit['replay_native']:,} | {row['minimum_clearance_m']:.6f} | "
                      f"{audit['minimum_physical_reserve_m']:.6f}")
        lines.append(f"| {row['method']} | {LABELS[status]} | {values} |")
    lines += [
        "", "V2796 retains the original screen write error and the audited stationary tape. V2797 retains the "
        "completed zero-motion screen. V2798 retains the five conditional assignments. The earlier V2734 "
        "phase pair remains a separate development ledger.", "",
        "[Standard archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)", "",
    ]
    return "\n".join(lines)
