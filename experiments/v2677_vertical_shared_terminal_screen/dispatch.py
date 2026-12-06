"""Freeze the completed dynamic comparison and equal terminal-opportunity screen."""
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
PARENT = RUNS / "v2671_vertical_equal_long_four_methods"
PAPER = RUNS / "v2676_vertical_equal_long_paper"
WAVE = "phase-v2677-vertical-shared-terminal-screen"
PARENT_WAVE = "phase-v2671-vertical-equal-long-four-methods"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PAPER / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2676-vertical-equal-long-paper"]).returncode:
            raise RuntimeError("The comparison paper wave has no owner or verified terminal state")
        time.sleep(5)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    report = helper.receipt(PARENT_WAVE + "-summary")
    binder.bound_git(base, summary, report)
    sources = [summary, report, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    inherited = {}
    for path, receipt in ((PARENT / "SOURCE_READBACK.json", report),
                          (RUNS / "v2637_staggered_signed_reference_physical/SOURCE_READBACK.json",
                           helper.receipt("phase-v2637-staggered-signed-reference-physical-readout"))):
        binder.bound_git(base, path, receipt)
        sources.extend((path, receipt))
        for name, sha in base.read(path)["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
    states = base.read(summary)["arms"]
    assert len(states) == 8
    for label, row in states.items():
        row["screen_eligible"] = bool(row["classification"] in ("other_nonarrival", "safety_refusal")
                                      and row["passed"] and row["terminal_distance_m"] <= .50)
        if not row["screen_eligible"]:
            continue
        assert row["stop_native"] == 2200 and row["replay_error"] == 0.
        receipt = helper.receipt(f"{PARENT_WAVE}-{label}-physical")
        scope = PARENT / label / "drive"
        for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT"):
            path = scope / f"{name}.json"
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
            sources.append(path)
        index = indexer.indexed_members(base, receipt, token)
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
            path = str((scope / "vehicle" / name).relative_to(ROOT))
            inherited[path] = index[path]
        sources.append(receipt)
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    eligibility = OUT / "ELIGIBILITY.json"
    record.save(eligibility, record.transport.encoded(states))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.extend((eligibility, once))
    freeze(base, record, sources, "Freeze equal terminal correction on archived dynamic stops", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*sources, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
