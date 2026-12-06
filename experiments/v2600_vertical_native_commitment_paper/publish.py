"""Publish the complete native commitment ledger as manuscript evidence."""
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2600-vertical-native-commitment-paper"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    physical = load(EXP / "v2599_vertical_native_matched_commitment/dispatch.py")
    earlier = physical.qualified
    verified_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (physical.OUT, earlier.OUT):
        assert (scope / "QUEUE.once").is_file()
        verified_closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / "PROTOCOL.md", HERE / "publish.py",
               ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"]
    bindings = {}

    def bind(tag, *metadata, trace_scope=None):
        receipt = helper.receipt(tag)
        proof = base.read(receipt)
        indexed = indexer.indexed_members(base, receipt, token)
        sources.extend((receipt, *metadata))
        for path in metadata:
            binder.bound_git(base, path, receipt)
            assert indexed[str(path.relative_to(ROOT))] == binder.digest(record, path)
        files = metadata
        if trace_scope is not None:
            files = (*files, *(trace_scope / "vehicle" / name for name in (
                "BODY_COMMANDS.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz",
                "SENSORS.json.gz", "CONTACTS.json.gz", "SETUP.json")))
        exact = {}
        for path in files:
            relative = str(path.relative_to(ROOT))
            assert indexed[relative] == binder.digest(record, path), relative
            exact[relative] = indexed[relative]
        bindings[tag] = {"release_id": proof["release_id"], "commit": proof["git_readback"]["commit"],
                         "archive_sha256": proof["archive_sha256"], "files": exact}
        return proof["release"]

    screen_path = earlier.OUT / "drive/RESULT.json"
    screen_release = bind(f"{earlier.WAVE}-readout", screen_path)
    summary_path = physical.OUT / "SUMMARY/drive/RESULT.json"
    summary_release = bind(f"{physical.WAVE}-summary", summary_path, physical.OUT / "ASSIGNMENTS.json")
    screen = base.read(screen_path)
    summary = base.read(summary_path)
    assert screen["completed"] and summary["new_formal_assignments"] == 0
    assert set(summary["arms"]) == set(physical.ARMS)
    rows = []
    for arm, (phase, method) in physical.ARMS.items():
        result = summary["arms"][arm]
        selector = screen["phases"][phase]["proposals"][method]["horizons"][str(physical.BLOCK)]
        assert result["modeled_progress_m"] == selector["modeled_distance_reduction_m"]
        dataset = physical.OUT / arm / "drive"
        classification = result["classification"]
        release = None
        physical_steps = result.get("physical_steps")
        if (dataset / "RESULT.json").is_file():
            reports = tuple(dataset / (name + ".json") for name in ("RESULT", *physical.AUDITS, "DECISION"))
            release = bind(f"{physical.WAVE}-{arm}-physical", *reports, trace_scope=dataset)
            physical_result = base.read(reports[0])
            assert all(result[key] == value for key, value in physical_result.items())
            replay, _, causal, trajectory, decision = (base.read(path) for path in reports[1:])
            assert replay["passed"] and causal["passed"] and trajectory["passed"]
            assert replay["replay_native"] == result["physical_steps"] == causal["physical_steps"]
            assert result["advance_native"] == decision["advance_native"] and result["stop_native"] == physical.STOP
        elif classification == "technical_censor":
            files = tuple(dataset / (name + ".json") for name in (
                "FAILURE", "REPLAY", "INDEPENDENT_AUDIT", "DECISION") if (dataset / (name + ".json")).is_file())
            trace_scope = dataset if (dataset / "vehicle/NATIVE_TRACE.npz").is_file() else None
            release = bind(f"{physical.WAVE}-{arm}-physical", *files, trace_scope=trace_scope)
            physical_steps = result["failure"].get("physical_steps")
        else:
            assert classification == "unexecuted"
        rows.append({"phase": phase, "method": method, "classification": classification, "release": release,
                     "modeled_progress_m": result["modeled_progress_m"],
                     "measured_progress_m": result.get("measured_distance_reduction_m"),
                     "terminal_distance_m": result.get("terminal_distance_m"),
                     "physical_steps": physical_steps,
                     "screen_reason": ("prediction refusal" if not result["screen_admitted"] else
                                       "below progress floor" if not result["eligible"] else "qualified")})
    counts = Counter(row["classification"] for row in rows)
    document = ROOT / "docs/PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md"
    lines = [
        "# Native first-block progress on the reserved dynamic route", "",
        "The east and west comparison arms within each phase reproduced the same measured departure. "
        "The comparison holds the public environment, original predictor, causal actor forecast, 3,400-step block "
        "and complete 2,200-step brake fixed. A native query was made from the measured state at departure. "
        "The earlier five-duration screen set the eligibility of physical arms. "
        "Each qualified command had to reproduce its complete certificate before physical execution.", "",
        "| Phase | Method | Screen result | Modeled progress (m) | Measured progress (m) | Terminal distance (m) | Native steps | Physical outcome |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        progress, distance = (f"{row[key]:.6f}" if row[key] is not None else "—"
                              for key in ("measured_progress_m", "terminal_distance_m"))
        status = row["classification"]
        outcome = "bounded nonarrival" if status == "other_nonarrival" else status.replace("_", " ")
        if row["release"]:
            outcome = f"[{outcome}]({row['release']})"
        model = f"{row['modeled_progress_m']:.6f}" if row["screen_reason"] != "prediction refusal" else "—"
        lines.append(f"| {row['phase'].title()} | {row['method']} | {row['screen_reason']} | {model} | {progress} | "
                     f"{distance} | {row['physical_steps'] or '—'} | {outcome} |")
    lines.extend(("", "Progress is the decrease in goal distance from the departure state to the end of braking. "
                  "The fixed duration comparison retains each adapter's own command, including speed and curvature. "
                  "The bounded nonarrivals end at the registered first-block boundary. "
                  "The phase-specific starts were selected using earlier measured qualification. "
                  "The results add zero formal assignments and describe first-block behavior on the tested route.", ""))
    if summary["arms"]["west-rpp"]["classification"] == "technical_censor":
        lines.extend(("The west RPP trace completed the full brake and exact replay, with zero bad contacts. "
                      "The time-aligned reserve audit returned −0.197728 m despite complete measured actor coverage. "
                      "The technical censor remains part of the physical ledger.", ""))
    lines.extend((f"[Native duration screen]({screen_release}) · [Physical registry and archive receipts]({summary_release})", ""))
    with document.open("x") as stream:
        stream.write("\n".join(lines))
    report = OUT / "drive/RESULT.json"
    report.parent.mkdir()
    record.save(report, record.transport.encoded({"passed": True, "arms": rows, "counts": dict(counts),
                                                  "new_formal_assignments": 0, "new_physical_steps": 0}))
    readback = OUT / "SOURCE_READBACK.json"
    record.save(readback, record.transport.encoded(bindings))
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    closure = helper.publish(base, "readout", OUT, [*sources, document, readback, OUT / "QUEUE.once"])
    for path in (document, report):
        binder.bound_git(base, path, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
