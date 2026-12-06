"""Freeze four archived stop states for the common transition gate."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
NATIVE = RUNS / "v2659_staggered_static_matched_full"
RPCCR = RUNS / "v2658_staggered_rpccr_terminal_physical"
CONTEXT = RUNS / "v2660_staggered_rpp_cusp_context"
PRIOR_PROFILE = RUNS / "v2655_staggered_rpccr_proposal_under_common_gate"
WAVE = "phase-v2661-staggered-common-shift-screen"
ARMS = {"rpccr": (RPCCR / "rpccr/drive", 6735),
        "rpp": (NATIVE / "rpp/drive", 6250), "dwa-signed": (NATIVE / "dwa-signed/drive", 7530),
        "mppi": (NATIVE / "mppi/drive", 10410)}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for path in (NATIVE, RPCCR, CONTEXT, PRIOR_PROFILE):
        assert (path / "QUEUE.once").is_file()
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    native_receipt = helper.receipt("phase-v2659-staggered-static-matched-full-rpp-physical")
    native_sources = NATIVE / "SOURCE_READBACK.json"
    binder.bound_git(base, native_sources, native_receipt)
    inherited = base.read(native_sources)["files"]
    context = helper.receipt("phase-v2660-staggered-rpp-cusp-context-readout")
    context_result = CONTEXT / "drive/RESULT.json"
    binder.bound_git(base, context_result, context)
    assert base.read(context_result)["original_return_reproduced"]
    profile = helper.receipt("phase-v2655-staggered-rpccr-proposal-under-common-gate-readout")
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    sources.extend((native_receipt, native_sources, context, context_result, profile))
    for name in ("RESULT.json", "SIGNED_REQUESTS.json"):
        path = PRIOR_PROFILE / "drive" / name
        binder.bound_git(base, path, profile)
        sources.append(path)

    for arm, (scope, tick) in ARMS.items():
        tag = ("phase-v2658-staggered-rpccr-terminal-physical-rpccr-physical" if arm == "rpccr"
               else f"phase-v2659-staggered-static-matched-full-{arm}-physical")
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for name in ("RESULT.json", "REPLAY.json", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            path = scope / name
            binder.bound_git(base, path, receipt)
            sources.append(path)
        terminal = base.read(scope / "RESULT.json")
        assert terminal["passed"] and terminal["physical_steps"] >= tick and terminal["replay_error"] == 0.
        assert terminal["classification"] == ("strict_arrival" if arm == "rpccr" else "other_nonarrival")
        for name in ("SETUP.json", "NATIVE_TRACE.npz", "INITIAL_STATE.npz", "SENSORS.json.gz",
                     "BODY_COMMANDS.json", "CONTACTS.json.gz"):
            path = str((scope / "vehicle" / name).relative_to(ROOT))
            assert inherited.setdefault(path, index[path]) == index[path]
        sources.append(receipt)
    for path, sha in inherited.items():
        assert binder.digest(record, ROOT / path) == sha, path

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sorted(set(sources)), "Freeze common forward motion and full-brake rule at four audited stops", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    receipt = helper.publish(base, "readout", OUT, [*set(sources), remote, console, OUT / "OWNED_CHILD"])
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
