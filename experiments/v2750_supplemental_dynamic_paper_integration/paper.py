"""Render a bounded manuscript update from the verified comparison ledger."""
from collections import Counter


METHODS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
LABELS = {"rp-ccr": "RP-CCR", "rp-ccr-axis": "Axis-only RP-CCR", "rpp": "RPP", "dwa": "DWA", "mppi": "MPPI"}
STATUSES = ("strict_arrival", "safety_refusal", "other_nonarrival", "technical_censor", "unexecuted")
LAYOUTS = {"south": "South", "west": "West", "north_offset": "North offset"}


def replace_once(text, before, after):
    assert text.count(before) == 1, before
    return text.replace(before, after, 1)


def summarize(evidence):
    arms = evidence["arms"]
    assert set(arms) == set(LAYOUTS)
    totals = {label: sum(scope[label] for scope in evidence["counts"].values()) for label in STATUSES}
    per_method = {}
    for method in METHODS:
        dispositions = Counter(row["classification"] for rows in arms.values() for label, row in rows.items()
                               if label.split("-", 1)[1] == method)
        assert sum(dispositions.values()) == 6
        per_method[method] = {label: dispositions[label] for label in STATUSES}
    assert sum(totals.values()) == 30 and all(sum(rows.values()) == 10 for rows in evidence["counts"].values())
    assert totals == {label: sum(rows[label] for rows in per_method.values()) for label in STATUSES}
    matched = []
    for layout, results in evidence["paired"].items():
        for phase, pair in results.items():
            mechanism = evidence["ablation_mechanisms"][layout][phase]
            if not pair["ablation_available"]:
                assert mechanism is None
                continue
            assert mechanism is not None and mechanism["exact_common_native"] >= 2200
            matched.append({"layout": layout, "phase": phase, "difference": pair["arrival_difference"],
                            "tapes_identical": mechanism["tapes_identical"],
                            "first_control_divergence": mechanism["first_realized_control_difference_native"],
                            "matched_admission": mechanism["matched_admission_witness"]})
    return {"totals": totals, "per_method": per_method, "ablation_pairs": matched}


def section(evidence, summary):
    totals = summary["totals"]
    method_counts = summary["per_method"]
    lines = [
        "### 6.10 Supplemental layouts and equal-budget ablations", "",
        "The south, west and north offset layouts were registered separately from the earlier north and east study. "
        "All six phases had an audited shared 2,200-step stationary prefix and a separately audited moving reference. "
        "The original 2,100-step commitment limit, 2,200-step brake and common forward permission checks apply. "
        "Each native proposer uses its declared interface and work ceiling. The RP-CCR ablation shares the full "
        "method's proposer, work limits and measured input and removes the periodic-history intersection.", "",
        f"Across the 30 registered slots there were {totals['strict_arrival']} strict arrivals, "
        f"{totals['safety_refusal']} safety refusals, {totals['other_nonarrival']} bounded nonarrivals, "
        f"{totals['technical_censor']} technical censors and {totals['unexecuted']} unexecuted slots. "
        "Two phases share each layout.", "",
        "| Layout | Slots | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, name in LAYOUTS.items():
        lines.append(f"| {name} | 10 | " + " | ".join(str(evidence["counts"][key][event]) for event in STATUSES) + " |")
    lines += ["", "| Method | Slots | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for method in METHODS:
        lines.append(f"| {LABELS[method]} | 6 | " + " | ".join(str(method_counts[method][event]) for event in STATUSES) + " |")
    lines += ["", "The paired contrasts below concern strict stopped arrival. Dispositions and terminal distances for each "
              "individual arm are available in the evidence ledger.", "",
              "| Layout and phase | Full RP-CCR arrival difference vs axis-only | First differing control step | Identical-input admission change |",
              "|---|---:|---:|---|"]
    for pair in summary["ablation_pairs"]:
        label = f"{LAYOUTS[pair['layout']]}, {pair['phase']}"
        first = str(pair["first_control_divergence"]) if pair["first_control_divergence"] is not None else "—"
        note = "—"
        if pair["matched_admission"]:
            change = pair["matched_admission"]
            a, b = change["actor_lower_m"]
            note = f"Step {change['native']:,}, {a:.3f} m vs {b:.3f} m"
        lines.append(f"| {label} | {pair['difference']:+d} | {first} | {note} |")
    lines += ["", "![Stopped goal distances in the three supplemental layouts](figures/supplemental_dynamic_transfer.svg)", "",
              "**Figure 12.** Circles show strict stopped arrival, squares show safety refusal and diamonds show bounded "
              "nonarrival. The vertical marker is the 0.45 m position component of the strict stopped-arrival rule. "
              "The figure leaves unavailable terminal distances blank.", "",
              "These counts describe the registered development layouts and interfaces. The two phases in each layout "
              "are paired observations. The available results do not establish a ranking across unseen environments. "
              "[Supplemental evidence ledger](../../PHASE_SUPPLEMENTAL_DYNAMIC_TRANSFER_20261207.md) · "
              "[Supplemental reproduction inventory](SUPPLEMENTAL_DYNAMIC_REPRODUCIBILITY_20261207.md)", "", ""]
    return "\n".join(lines)


def update(text, evidence, summary):
    text = replace_once(text, "including the two dynamic layouts in Sections 6.8 and 6.9.",
                        "including the dynamic comparisons in Sections 6.8–6.10.")
    method = summary["per_method"]
    abstract = ("The comparable dynamic tranche included five layouts and two registered phases per layout. "
                "Periodic history changed admission under matched inputs in the earlier north and east studies. "
                "Only full RP-CCR reached strict arrival in the affected north phase. In the three supplemental layouts, "
                f"full and axis-only RP-CCR had {method['rp-ccr']['strict_arrival']} and {method['rp-ccr-axis']['strict_arrival']} "
                "strict arrivals in six registered slots each. The three baselines had "
                f"{method['rpp']['strict_arrival']}, {method['dwa']['strict_arrival']} and {method['mppi']['strict_arrival']} "
                "strict arrivals in six slots each. The measured admission effect and task outcomes vary by phase. "
                "Ranking across unseen environments and online real-time performance remain open.")
    start = text.index("We then compared full RP-CCR")
    end = text.index("\n\n**Keywords:**", start)
    text = text[:start] + abstract + text[end:]
    text = replace_once(text, "trace paired admission decisions in two dynamic layouts.",
                        "trace paired admission decisions and report controlled development comparisons across five dynamic layouts.")
    text = replace_once(text, "## 7. Discussion", section(evidence, summary) + "## 7. Discussion")
    conclusion = ("The supplemental comparisons retain the same brake and commitment contract and distinguish "
                  "full-method performance from the periodic-history ablation. The measured outcomes support "
                  "phase-specific statements about admission and strict arrival. Overall superiority remains unresolved.")
    text = replace_once(text, "These comparisons support a phase-specific admission effect and one observed arrival gain. Overall superiority remains unresolved.",
                        conclusion)
    assert "### 6.10" in text and "**Figure 12.**" in text and text.count("72 assignments") == 1
    return text
