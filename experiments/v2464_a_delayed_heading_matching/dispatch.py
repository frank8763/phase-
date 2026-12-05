"""Bind the original A1 forecast inputs for the fixed delayed-motion screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2464-a-delayed-heading-matching"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
PARENT = RUNS / "v2450_a_bounded_causal_timing_transfer"
PARENT_WAVE = "phase-v2450-a-bounded-causal-timing-transfer"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior = RUNS / "v2463_a_delayed_view_matching"
    assert (prior / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Saved A1 root diagnostic for one fixed delayed heading correction."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    paper_receipt = helper.receipt("phase-v2463-a-delayed-view-matching-readout")
    paper_result = prior / "drive/RESULT.json"
    binder.bound_git(base, paper_result, paper_receipt)
    source = [once, paper_receipt, paper_result, *(HERE / name for name in ("PROTOCOL.md","dispatch.py","run.py"))]
    source += [EXP / name for name in (
        "v2463_a_delayed_view_matching/run.py", "v2345_crossing_causal_refuge_screen/screen.py",
        "v2439_a_causal_paired_navigation/run.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
    )]
    inherited = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for arm in ARMS:
        directory = PARENT / arm
        drive = directory / CASE / "NAVIGATE/drive"
        log = drive / "ACTIVE_OBSERVATION.jsonl"
        receipt = helper.receipt(f"{PARENT_WAVE}-{arm}-physical")
        binder.bound_git(base, log, receipt)
        source.extend((log, receipt))
        index = indexer.indexed_members(base, receipt, token)
        for path in [
            directory / "PREFLIGHT.json",
            *(drive / "vehicle" / name for name in (
                "BODY_COMMANDS.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "SETUP.json")),
        ]:
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[relative]
            inherited[relative] = index[relative]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the fixed delayed-heading correction", frozen, inherited)
    ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
        ready.rename(saved)
    try:
        console = helper.invoke(base, "delayed", "compute", 180)
    finally:
        with base.locks():
            assert not ready.exists()
            saved.rename(ready)
    owner = OUT / "OWNED_CHILD"
    output = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*source, frozen, console, *([owner] if owner.is_file() else [])])
    binder.bound_git(base, output, receipt)
    assert base.read(output)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
