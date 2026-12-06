"""Render the independent development ledgers without pooling their outcomes."""


def status_counts(arms, valid):
    counts = dict.fromkeys(valid, 0)
    for row in arms.values():
        counts[row["classification"]] += 1
    return counts


def outcome_text(status):
    names = {"strict_arrival": "strict arrival", "safety_refusal": "safety refusal",
             "other_nonarrival": "bounded nonarrival", "technical_censor": "technical censor",
             "unexecuted": "unexecuted slot"}
    fields = [f"{number} {names[key]}{'s' if number != 1 else ''}" for key, number in status.items()]
    return ", ".join(fields[:-1]) + " and " + fields[-1]


def west_text(data):
    speed, mppi = data["west_speed"], data["west_mppi"]
    lines = []
    if speed["verified"]:
        lines += [
            "The west speed rule added at most one complete 0.10 m/s certificate at each originally admitted "
            "0.08 m/s request. Each method retained the original safety tests and the same per-request allowance.", "",
            "| Certified-speed arm | Outcome | Motion steps | Wait steps | Stopped distance (m) | Extra proofs / used |",
            "|---|---|---:|---:|---:|---:|",
        ]
        for arm in (speed["arms"][key] for key in ("rp-ccr", "rp-ccr-axis")):
            classification = arm["classification"].replace("_", " ")
            result = "— | — | — | —"
            if arm["classification"] in ("strict_arrival", "safety_refusal", "other_nonarrival"):
                proof = arm["speed_selection"]
                result = (f"{arm['movement_native']:,} | {arm['causal_wait_blocks'] * 500:,} | "
                          f"{arm['terminal_distance_m']:.3f} | {proof['additional_certificates_attempted']} / "
                          f"{proof['speed_candidates_executed']}")
            lines.append(f"| {arm['method']} | {classification} | {result} |")
        old = speed["original_rpp"]
        lines += ["", f"The original west RPP arm used {old['movement_native']:,} motion steps and "
                        f"stopped at {old['terminal_distance_m']:.3f} m. The speed arms are a separate "
                        "development comparison on this measured stop.", ""]
    else:
        lines += ["The west certified-speed continuation lacks a verified terminal ledger.", ""]
    if mppi["verified"] and "terminal_distance_m" in mppi["outcome"]:
        row = mppi["outcome"]
        lines += [f"From the exact west post-wait root, MPPI used {row['movement_native']:,} motion steps "
                  f"and stopped at {row['terminal_distance_m']:.3f} m with outcome "
                  f"{row['classification'].replace('_', ' ')}. The original immediate-departure MPPI arm "
                  "remains in the five-arm west ledger. This added arm controls the recorded departure state "
                  "for comparison with the four already measured west tails.", ""]
    else:
        lines += ["The separate MPPI continuation at the shared west departure has a technical or unavailable disposition.", ""]
    return lines


def edited(original, data, match, renderer, order):
    heading = "\n## 7. Discussion\n"
    assert original.count(heading) == original.count("Sections 6.8–6.13") == 1
    original = original.replace("Sections 6.8–6.13", "Sections 6.8–6.14", 1)
    old = "The audit found 1 admission changes over the matched candidate set."
    if old in original:
        original = original.replace(old, "The audit found one admission change over the matched candidate set.", 1)
    text = [
        "### 6.14 South full continuations and west timing and speed follow-ups", "",
        "The south continuations shared the same step-8,300 measured refreshed root described in §6.13. "
        "The original screen admitted forward requests in all five arms. Every arm checked its archived first reply "
        "against the measured observation and initial brake proof. Subsequent decisions used the arm's own causal "
        "measurements and registered native interface.", "",
        "The five south assignments yielded " + outcome_text(status_counts(data["arms"], renderer.DISPOSITIONS)) + ".", "",
        *renderer.outcome_table(data["arms"], order), "", *renderer.describe_match(match),
        "![Measured distance and clearance after the common south refreshed root](figures/south_positive_refresh_continuation.svg)", "",
        "**Figure 15.** Simulated time starts at the common south refreshed root. Dashed traces show the complete final "
        "2,200-step brake. The terminal symbols and clearance references use the conventions of Figure 14.", "",
        *west_text(data),
        "These continuations apply to the measured roots and registered interfaces. The recorded changes in waiting and "
        "motion modify the actor phase seen by subsequent decisions. The original west, south and north allocations "
        "remain available as distinct development ledgers. "
        "[Reproduction inventory for the follow-up comparisons](REFRESHED_COMPARISON_REPRODUCIBILITY_20261207.md)", "",
    ]
    return original.replace(heading, "\n" + "\n".join(text) + heading, 1)


def inventory(data, match, renderer, order):
    text = ["# Reproducing the south continuations and west follow-ups", "",
            "Use the south 8,300-step measured anchor and the respective archived west 6,025-step and 7,525-step roots. "
            "The first proposals and phase, route, actuator and observation bindings are part of each archived scope. "
            "Retain the original 2,200-step brake and the 0.15 m physical and 0.24353421020226934 m prediction gates.", "",
            "| Scope | Git commit | Independent Release |",
            "|---|---|---|"]
    for label, record in data["archives"].items():
        text.append(f"| {label} | `{record['commit'][:9]}` | [Verified archive]({record['release']}) |")
    text += ["", *renderer.outcome_table(data["arms"], order), "", *renderer.describe_match(match), *west_text(data),
             "Replay and independent audit records remain with the original continuation archives. The original "
             "technical recovery scope and measured anchors are retained.", "",
             "[Archive verifier](../../../experiments/v2725_north_reproduction_package/verify_archive.py)"]
    return "\n".join(text) + "\n"
