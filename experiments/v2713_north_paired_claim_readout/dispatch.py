"""Publish the verified north comparison and the scope of the evidence."""
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2713-north-paired-claim-readout"
WAVES = {
    "Later measured stop": ("v2711_north_paired_methods", "phase-v2711-north-paired-methods"),
    "Natural reset stop": ("v2712_north_paired_reset_departure", "phase-v2712-north-paired-reset-departure"),
}
PHASES = ("east", "west")
METHODS = ("rp-ccr", "rpp", "dwa", "mppi", "rp-ccr-axis")
LABELS = {
    "strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal",
    "other_nonarrival": "Bounded nonarrival", "technical_censor": "Technical censor",
    "unexecuted": "Unexecuted",
}
AUDITED = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
REPORT = ROOT / "docs/PHASE_NORTH_DYNAMIC_PAIRED_CLAIMS_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def table(rows):
    lines = ["| Phase | Method | Terminal outcome | New motion steps | Solver calls | Distance (m) |",
             "|---|---|---|---:|---:|---:|"]
    for phase in PHASES:
        for method in METHODS:
            row = rows[f"{phase}-{method}"]
            distance = row.get("terminal_distance_m")
            endpoint = f"{distance:.3f}" if distance is not None else "—"
            lines.append(f"| {phase.title()} | {method.upper()} | {LABELS[row['classification']]} | "
                         f"{row.get('movement_native', '—')} | {row.get('solver_calls', '—')} | {endpoint} |")
    return lines


def evaluate(rows, phase):
    full, ablation = (rows[f"{phase}-{label}"] for label in ("rp-ccr", "rp-ccr-axis"))
    pair = [rows[f"{phase}-{label}"] for label in METHODS[:-1]]
    completed = all(row["classification"] not in ("technical_censor", "unexecuted") for row in pair)
    full_available, ablation_available = (
        row["classification"] not in ("technical_censor", "unexecuted") for row in (full, ablation)
    )
    ablation_complete = full_available and ablation_available

    def strict(row):
        return row["classification"] == "strict_arrival"

    contrast = {
        "four_method_comparison_complete": completed,
        "rpccr_arrival": strict(full),
        "baselines_arrived": sum(strict(row) for row in pair[1:]),
        "rpccr_only_arrival": completed and strict(full) and not any(strict(row) for row in pair[1:]),
        "mechanism_comparison_complete": ablation_complete,
        "arrival_effect": int(strict(full)) - int(strict(ablation)) if ablation_complete else None,
    }
    if ablation_complete:
        contrast["additional_movement_steps"] = full["movement_native"] - ablation["movement_native"]
        contrast["distance_reduction_m"] = ablation["terminal_distance_m"] - full["terminal_distance_m"]
        contrast["full_and_ablated_proposal_calls"] = [full["solver_calls"], ablation["solver_calls"]]
    return contrast


def write_report(results, urls):
    report = ["# North shifted-west opening with a horizontal dynamic obstacle", "",
              "Each phase used the same measured prefix within each wave. The two waves start at different "
              "stopped states. Both retain the same predictive and physical limits and the full 2,200-step brake.",
              ""]
    for label, entry in results.items():
        report.extend((f"## {label}", "", *table(entry["arms"]), ""))
        for phase, contrast in entry["paired"].items():
            if contrast["mechanism_comparison_complete"]:
                movement = contrast["additional_movement_steps"]
                improvement = contrast["distance_reduction_m"]
                calls = contrast["full_and_ablated_proposal_calls"]
                report.append(f"{phase.title()} full RP-CCR versus its axis-only ablation changed motion by "
                              f"{movement:+,d} steps and reduced terminal distance by {improvement:+.3f} m. "
                              f"The two arms made {calls[0]} and {calls[1]} native calls respectively.")
            else:
                report.append(f"{phase.title()} has an incomplete auditable ablation pair.")
        report.extend(("", f"[Verified wave summary]({urls[label]})", ""))
    report.extend((
        "## Supported claim", "",
        "The original vertical-corridor comparison found two RP-CCR arrivals and zero arrivals across "
        "the six baseline slots. The north static map produced one RP-CCR arrival, while the east static "
        "map produced no arrivals in any method. The north dynamic phases above share a single layout. "
        "These conditional results describe recorded configurations and budgets. They do not establish "
        "overall superiority or support treating repeated starts on one map as independent layout replications.",
        "",
        "The history ablation holds the RP-CCR proposal binary and compute ceilings fixed. Its results "
        "attribute only the contribution of the periodic-history intersection in this admission policy.",
        "",
        "- [Original dynamic corridor comparison](PHASE_VERTICAL_EQUAL_LONG_COMPARISON_20261206.md)",
        "- [Prospective static comparisons](PHASE_TWO_PROSPECTIVE_STATIC_LAYOUTS_20261206.md)", "",
    ))
    with REPORT.open("x") as stream:
        stream.write("\n".join(report))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user", "is-active", "--quiet"]
    for name, unit in WAVES.values():
        scope = RUNS / name
        while subprocess.run([*ctl, unit]).returncode == 0:
            time.sleep(15)
        assert (scope / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    closed = helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [HERE / "PROTOCOL.md", HERE / "dispatch.py", once]
    results, urls = {}, {}
    for label, (name, tag) in WAVES.items():
        scope = RUNS / name
        closed(scope)
        summary = scope / "SUMMARY/drive/RESULT.json"
        receipt = helper.receipt(tag + "-summary")
        proof = binder.bound_git(base, summary, receipt)
        urls[label] = proof["release"]
        index = indexer.indexed_members(base, receipt, token)
        relative = str(summary.relative_to(ROOT))
        assert index[relative] == proof["git_readback"]["files"][relative]
        source.extend((summary, receipt, scope / "QUEUE_EXIT", scope / "OWNED_CHILD"))
        rows = base.read(summary)["arms"]
        assert set(rows) == {f"{phase}-{method}" for phase in PHASES for method in METHODS}
        for arm, row in rows.items():
            if "release_id" not in row:
                continue
            arm_receipt = helper.receipt(f"{tag}-{arm}")
            drive = scope / arm / "drive"
            proof = binder.bound_git(base, drive / "RESULT.json", arm_receipt)
            assert row["release_id"] == proof["release_id"]
            assert row == {**base.read(drive / "RESULT.json"), "release_id": proof["release_id"]}
            for filename in AUDITED:
                file = drive / filename
                binder.bound_git(base, file, arm_receipt)
                assert base.read(file)["passed"]
            source.append(arm_receipt)
        counts = Counter(row["classification"] for row in rows.values())
        results[label] = {"counts": {key: counts[key] for key in LABELS}, "arms": rows,
                          "paired": {phase: evaluate(rows, phase) for phase in PHASES}}
    write_report(results, urls)
    drive = OUT / "drive"
    drive.mkdir()
    result = drive / "RESULT.json"
    record.save(result, record.transport.encoded({
        "layout": "north_shifted_west_opening", "comparisons": results,
        "overall_superiority_supported": False, "new_formal_assignments": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*source, REPORT])
    for file in (result, REPORT):
        binder.bound_git(base, file, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
