"""Summarize only the six sealed natural-reset 2,100-step dynamic comparisons."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
OUT = RUNS / Path(__file__).parent.name
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
INVENTORY = PAPER.with_name("NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md")
SCOPES = {
    "North, shifted west": ("v2723_north_commitment_continuation_paper/drive", "phase-v2723-north-commitment-continuation-paper-readout", ("east", "west")),
    "East": ("v2734_east_dynamic_paired_transfer/SUMMARY/drive", "phase-v2734-east-dynamic-paired-transfer-summary", ("positive", "negative")),
    "South": ("v2746_south_dynamic_paired_transfer/SUMMARY/drive", "phase-v2746-south-dynamic-paired-transfer-summary", ("positive", "negative")),
    "West": ("v2747_west_dynamic_paired_transfer/SUMMARY/drive", "phase-v2747-west-dynamic-paired-transfer-summary", ("positive", "negative")),
    "North, offset": ("v2748_north_offset_dynamic_paired_transfer/SUMMARY/drive", "phase-v2748-north-offset-dynamic-paired-transfer-summary", ("positive", "negative")),
    "North, staggered": ("v2827_staggered_dynamic_readout/drive", "phase-v2827-staggered-dynamic-readout", ("positive", "negative")),
}
SCREEN = RUNS / "v2829_staggered_static_terminal_screen/drive/RESULT.json"
SCREEN_TAG = "phase-v2829-staggered-static-terminal-screen-readout"
METHODS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
OUTCOMES = ("strict_arrival", "safety_refusal", "other_nonarrival", "technical_censor", "unexecuted")


def read(path):
    return json.loads(path.read_bytes())


def receipt(tag):
    return RUNS / f"{tag}-20261206-transport/REMOTE_CLOSURE.json"


def summarize():
    rows = {}
    for name, (scope, tag, phases) in SCOPES.items():
        path = RUNS / scope / "RESULT.json"
        proof = read(receipt(tag))
        digest = proof["git_readback"]["files"][str(path.relative_to(ROOT))]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest and proof["verified_members"] > 0
        ledger = read(path)
        if "motion_block_cap" in ledger:
            assert ledger["motion_block_cap"] == 2100 and ledger["anchor"] == "natural_reset_2200"
        elif name == "North, shifted west":
            assert ledger["cohorts"][-1][:2] == ["Natural reset stop", 2100]
        arms = ledger["arms"]
        assert set(arms) == {f"{phase}-{method}" for phase in phases for method in METHODS}
        assert all(row["classification"] in OUTCOMES for row in arms.values())
        assert all(row["physical_steps"] >= 4400 and row["stop_native"] == 2200 for row in arms.values())
        assert all(row.get("matched_prefix_native", 2200) == 2200 for row in arms.values())
        counts = Counter(row["classification"] for row in arms.values())
        arrived = {method: [phase for phase in phases if arms[f"{phase}-{method}"]["classification"] == "strict_arrival"]
                   for method in METHODS}
        rows[name] = {"strict_arrivals_by_method": arrived, "outcomes": dict.fromkeys(OUTCOMES, 0) | counts,
                      "ablation_arrival_difference": {phase: int(phase in arrived["rp-ccr"]) - int(phase in arrived["rp-ccr-axis"])
                                                      for phase in phases},
                      "ledger_sha256": digest, "commit": proof["git_readback"]["commit"], "release": proof["release"]}
    return rows


def comparison_text(rows):
    lines = [
        "### 6.18 Dynamic outcomes at the 2,100-step commitment limit", "",
        "The six comparisons below used two registered actor phases per layout and a 2,200-step stationary prefix. "
        "Each method was assigned both phases. The shared motion bank had a 2,100-step maximum and the original complete "
        "brake. Each row describes one registered layout and its own controller adaptations.", "",
        "| Layout | RP-CCR | Axis-only RP-CCR | RPP | DWA | MPPI | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, row in rows.items():
        outcomes, arrivals = row["outcomes"], row["strict_arrivals_by_method"]
        lines.append(f"| [{label}]({row['release']}) | "
                     + " | ".join([*(f"{len(arrivals[method])}/2" for method in METHODS),
                                   *(str(outcomes[key]) for key in OUTCOMES[1:])]) + " |")
    lines.extend(("", "Method columns count strict stopped arrivals. An arrival difference between full and axis-only "
                  "RP-CCR occurred in the east phase of the shifted-west north layout and in the negative phase of "
                  "the north offset layout. Within each of those two ablation pairs, only full RP-CCR reached the strict goal. RPP also "
                  "reached the strict goal in the affected north offset phase. Both RP-CCR configurations had the same "
                  "arrival status in the ten other pairs. These observations describe the registered phases and layouts. "
                  "Ranking on unseen environments remains open.", ""))
    return "\n".join(lines)


def screen_text(screen, url):
    entries = screen["entries"]
    assert len(entries) == 4
    assert [key for key, row in entries.items() if row["screen_eligibility"] == "eligible"] == ["rpp"]
    row = entries["rpp"]["screen"]
    assert row["screen_disposition"] == "completed" and len(row["attempts"]) == 12
    forward = sum(a["modeled_strict_endpoint"] and a["gear"] == 1 for a in row["attempts"])
    reverse = sum(a["modeled_strict_endpoint"] and a["gear"] == -1 for a in row["attempts"])
    selected = row["selected_forward"]
    selection = "The internal selection window admitted no forward arc."
    if selected:
        selection = (f"The selected forward arc used {selected['command'][0]:.2f} m/s for "
                     f"{selected['duration_native']} steps. Its predicted stopped distance and heading error "
                     f"were {selected['terminal_distance_m']:.3f} m and {selected['terminal_heading_rad']:.3f} rad.")
    return (f"Applying the same 0.50 m terminal analysis band to all four static outcomes admitted only the "
            f"RPP stop at step {row['root_native']:,}. The saved-state screen evaluated twelve arcs and a full "
            f"brake per arc. {forward} of eight forward arcs and {reverse} of four reverse arcs met the "
            f"predicted strict pose gate. {selection} V2814 retains the original RPP bounded nonarrival. "
            f"[Verified terminal screen]({url})")


def main():
    assert os.sched_getaffinity(0) == {6}
    rows = summarize()
    assert [d for row in rows.values() for d in row["ablation_arrival_difference"].values() if d] == [1, 1]
    evidence = read(OUT / "INPUT_READBACK.json")
    for path, digest in evidence["files"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest, path
    text = None
    if evidence["verified_static_screen"]:
        screen = read(SCREEN)
        assert screen["new_vehicle_steps"] == screen["new_native_queries"] == screen["new_physical_replay_steps"] == 0
        text = screen_text(screen, read(receipt(SCREEN_TAG))["release"])
    before = PAPER.read_text()
    marker = "#### Four-method dynamic comparison and RP-CCR forecast ablation"
    discussion = "## 7. Discussion"
    assert before.count(marker) == before.count(discussion) == 1 and "### 6.18 " not in before
    updated = before.replace("Sections 6.8–6.17", "Sections 6.8–6.18", 1)
    if text:
        updated = updated.replace(marker, text + "\n\n" + marker, 1)
    old = "The paired evidence establishes local admission effects and one observed arrival difference."
    new = "The paired evidence establishes local admission effects and arrival differences in two registered phase pairs."
    assert updated.count(old) == 1
    updated = updated.replace(old, new, 1)
    updated = updated.replace(discussion, comparison_text(rows) + "\n" + discussion, 1)
    inventory = INVENTORY.read_text()
    inventory += (
        "\n## Static terminal screen and comparison table\n\n"
        + ((text + "\n\n") if text else "") + "The original V2828 claim report used the phrase “four baseline slots” for the negative "
          "dynamic phase. The four-system result contains RP-CCR and three baseline slots. The axis-only RP-CCR "
          "slot belongs to the forecast ablation. The checked V2827 ledger supplies both denominators.\n\n"
          "Section 6.18 takes each layout's two-phase results from the six ledgers linked in the table. "
          "The readout records each source Git commit, Release locator and ledger digest.\n"
    )
    PAPER.write_text(updated)
    INVENTORY.write_text(inventory)
    drive = OUT / "drive"
    drive.mkdir()
    (drive / "RESULT.json").write_text(json.dumps({"layouts": rows, "static_screen": str(SCREEN.relative_to(ROOT)) if text else None,
        "new_vehicle_steps": 0, "new_native_queries": 0, "new_physical_replay_steps": 0,
        "new_formal_assignments": 0}, indent=2) + "\n")


if __name__ == "__main__":
    main()
