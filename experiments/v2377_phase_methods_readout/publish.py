"""Publish the tracking diagnostic and completed sensitivity comparison for the paper."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2377_phase_methods_readout"
TRACKING = RUNS / "v2376_static_reverse_tracking"
MOTION = RUNS / "v2375_b_remaining_phase_arms"
REPORT = ROOT / "docs/PHASE_SHIFTED_DYNAMIC_AND_STATIC_TRACKING_20261206.md"


def closure(tag):
    return RUNS / f"phase-{tag}-20261206-transport/REMOTE_CLOSURE.json"


def publish_geometry(base):
    record = base.record
    observed = TRACKING / "drive/RESULT.json"
    parents = []
    checks = base.read(observed)
    assert (TRACKING / "QUEUE_EXIT").read_text().strip() == "0"
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for row in checks["rows"]:
        task = row["task"]
        tag = task.replace("_", "-")
        receipt = closure(f"v2330-{tag}-reference")
        proof = base.read(receipt)
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        data = record.get_bytes(asset, token)
        assert record.transport.sha(data) == proof["index_sha256"]
        index = json.loads(data)
        assert index["sha256"] == proof["archive_sha256"]
        name = f"runs/v2330_static_terminal_alignment/{task}/REFERENCE/drive/vehicle/NATIVE_TRACE.npz"
        member, = [item for item in index["members"] if item["name"] == name]
        assert member["sha256"] == row["archive_trace_sha256"] == record.transport.sha((ROOT / name).read_bytes())
        parents.append(receipt)
    source = ROOT / "experiments/v2376_static_reverse_tracking"
    files = [source / "PROTOCOL.md", source / "screen.py", observed, TRACKING / "QUEUE.once", TRACKING / "OWNED_CHILD", *parents]
    with base.locks():
        record.sync(files, "Record geometric attribution of the reverse reference tracking loss")
        record.archive(TRACKING, "phase-v2376-static-reverse-tracking-20261206", extra=files)
    return checks, closure("v2376-static-reverse-tracking")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+4800
    while not (MOTION / "QUEUE_EXIT").is_file():
        live = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2375-b-remaining-arms.service"])
        assert live.returncode == 0 and time.monotonic()+300 < deadline
        time.sleep(10)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    spec = importlib.util.spec_from_file_location("phase_v2377_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    record.transport.api = base.transport_api
    geometry, geom_receipt = publish_geometry(base)
    states_path = MOTION / "ASSIGNMENTS.json"
    states = base.read(states_path)
    lines = ["# Shifted B comparisons and reverse static tracking · 2026-12-06", "",
             "Both dynamic conditions used the same B course and the preregistered fresh sensing seed. The shift changes the actor phase at reset. The fixed reference wait is used solely to verify physical feasibility.", "",
             "| Actor phase shift | Reference | Short only | Long enabled | Shared native steps | First long trigger |",
             "| --- | --- | --- | --- | ---: | ---: |"]
    outputs = {}
    evidence = [states_path, geom_receipt]
    for condition, state in states.items():
        display = {"minus4": "−4 s", "plus4": "+4 s"}[condition]
        pair = MOTION / condition / "PAIR/drive/RESULT.json"
        common, trigger = "—", "—"
        if state["pair_verified"]:
            receipt = closure(f"v2375-b-remaining-arms-{condition}-pair")
            proof = base.read(receipt)
            assert proof["verified_members"] > 0
            assert record.transport.sha(pair.read_bytes()) == proof["git_readback"]["files"][str(pair.relative_to(ROOT))]
            result = base.read(pair)
            assert result["passed"]
            common = str(result["paired_prefix"]["same_measured_prefix_native"])
            trigger = str(result["causal_trigger_native"]) if result["causal_trigger_native"] is not None else "—"
            outputs[condition] = result
            evidence.extend((receipt, pair))
        short = "technical censor, supplemental audit verifies safety refusal" if state.get("short_supplement") else state["SHORT"]
        lines.append(f"| {display} | {state['reference']} | {short} | {state['LONG']} | {common} | {trigger} |")
    for name, pair in outputs.items():
        short, long = (pair["arms"][method] for method in ("SHORT", "LONG"))
        label = "−4 s" if name == "minus4" else "+4 s"
        lines += ["", f"At {label}, the short and long arms stopped {short['goal_distance_m']:.3f} m and {long['goal_distance_m']:.3f} m from the goal, respectively. Both include the full 2,200-step stop."]
    reverse = next(row for row in geometry["rows"] if row["task"] == "east_west_aligned")
    worst = reverse["same_tick_clearance_m"]
    lines += ["", "## Reverse static tracking", "",
              f"At native step {reverse['observed_worst_native']:,}, the observed conservative footprint clearance was {worst['observed']:.3f} m. Placing the footprint at the planned center while retaining the actual heading gave {worst['planned_center_observed_heading']:.3f} m. Using the actual center and planned heading gave {worst['observed_center_planned_heading']:.3f} m. The actual route exhibited both tracking deviations. These pose substitutions localize a failure mode without simulating a controller correction.", "",
              "The static comparison, the two negative A pairs and all B outcomes belong to development conditions. The original technical censors and formal denominators are preserved. [Core overnight comparison](PHASE_OVERNIGHT_PAIRED_EVIDENCE_20261206.md)", ""]
    record.save(REPORT, "\n".join(lines).encode())
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"states": states, "paired_outcomes": outputs,
                "static_tracking": geometry, "new_physical_steps": 0, "new_formal_tasks": 0}))
    files = [HERE / "publish.py", REPORT, result, *evidence]
    with base.locks():
        record.sync(files, "Add the shifted dynamic pairs and static tracking evidence to the paper readout")
        record.archive(OUT, "phase-v2377-methods-readout-20261206", extra=files)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
