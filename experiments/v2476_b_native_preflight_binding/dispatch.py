"""Freeze the archived B −0.30 m dense-causal assignment before testing native outputs."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2476-b-native-preflight-binding"
CASE = "visible_crossing_B"
SITE = "minus30"
ARMS = ("rpp", "dwa", "mppi")
ROOTS = {}
PARENT = RUNS / "v2407_joint_crossing_pairs"
REFERENCE = RUNS / "v2406_joint_crossing_references"
REGISTERED = PARENT / SITE
DENSE = REGISTERED / CASE / "DENSE/drive"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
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
            value["body"] = "Common B-crossing causal root and native-feedback entry predictions."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]

    def bind(path, tag, *, read=True):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path) if read else None

    failed = RUNS / "v2474_b_native_feedback_preflight"
    assert (failed / "QUEUE_EXIT").read_text().strip() == "1"
    failure = failed / "native-preflight.console"
    assert "native_query() takes 6 positional arguments but 7 were given" in failure.read_text()
    bind(failure, "phase-v2474-b-native-feedback-preflight-readout", read=False)
    source.extend((failed / "QUEUE_EXIT", failed / "QUEUE.once"))
    readout = RUNS / "v2473_a_native_feedback_paper_table/drive/RESULT.json"
    assert bind(readout, "phase-v2473-a-native-feedback-paper-table-readout")["passed"]
    static = bind(RUNS / "v2411_static_tracking_reserve_trial/SOURCE_READBACK.json",
                  "phase-v2411-static-tracking-reserve-north-south-full-pose-certificate")
    inherited = dict(static["files"])
    dense_tag = "phase-v2407-joint-crossing-pairs-minus30-dense"
    for name in ("RESULT.json", "TRAJECTORY_AUDIT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "LONG_CERTIFICATE.json"):
        path = DENSE / name
        value = bind(path, dense_tag)
        if name.endswith("AUDIT.json") or name == "REPLAY.json":
            assert value["passed"]
    for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json"):
        bind(REGISTERED / name, dense_tag)
    pair = REGISTERED / "PAIR/drive/RESULT.json"
    assert bind(pair, "phase-v2407-joint-crossing-pairs-minus30-pair")["shared_prefix"]["same_measured_prefix_native"] == 3045
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    index = indexer.indexed_members(base, helper.receipt(dense_tag), token)
    for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz"):
        path = DENSE / "vehicle" / name
        relative = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == index[relative]
        inherited[relative] = index[relative]
    for name in ("BOOTSTRAP.jsonl", "CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl"):
        path = DENSE / name
        relative = str(path.relative_to(ROOT))
        assert binder.digest(record, path) == index[relative]
        inherited[relative] = index[relative]
    assert all(binder.digest(record, ROOT / key) == sha for key, sha in inherited.items())
    source.extend(EXP / name for name in (
        "v2390_dense_causal_prospective/run.py", "v2382_shifted_crossing_pairs/run.py",
        "v2351_online_causal_refuge/run.py", "v2469_dynamic_native_proposal_binding/run.py",
        "v2361_crossing_periodic_constraint_tube/tube.py", "v2352_online_entry_trace_validation/screen.py",
        "v2385_shifted_certificates_attribution/screen.py",
    ))
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze native feedback at the verified B causal root", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "native", "preflight", 300)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    owner = OUT / "OWNED_CHILD"
    archive = helper.publish(base, "readout", OUT, [*source, proof, console, *([owner] if owner.is_file() else [])])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, archive)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
