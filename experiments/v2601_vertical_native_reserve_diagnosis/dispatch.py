"""Archive a saved-state diagnosis without changing the experiment classifications."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2601-vertical-native-reserve-diagnosis"
TRIALS = ("west-rpp", "west-dwa")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


physical = load(EXP / "v2599_vertical_native_matched_commitment/dispatch.py")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(physical.OUT)
    assert (physical.OUT / "QUEUE.once").is_file()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    old_manifest = physical.OUT / "SOURCE_READBACK.json"
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    inherited = base.read(old_manifest)["files"]
    for arm in TRIALS:
        scope = physical.OUT / arm / "drive"
        receipt = helper.receipt(f"{physical.WAVE}-{arm}-physical")
        indexed = indexer.indexed_members(base, receipt, token)
        console = physical.OUT / f"{arm}-capture.console"
        terminal = "FAILURE.json" if arm == "west-rpp" else "RESULT.json"
        reports = (old_manifest, console, scope / terminal, *(scope / name for name in (
            "DECISION.json", "REPLAY.json", "INDEPENDENT_AUDIT.json")))
        for path in reports:
            binder.bound_git(base, path, receipt)
        sources.extend((receipt, *reports))
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json",
                     "CONTACTS.json.gz", "SENSORS.json.gz"):
            path = scope / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            digest = binder.digest(record, path)
            assert digest == indexed[relative], relative
            inherited[relative] = digest
    sources = sorted(set(sources))
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, [*sources, once], "Freeze reserve diagnosis on the captured RPP and DWA traces", remote, inherited)
    review, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert review.read_text().startswith("V2332 alternate dynamic phase closed")
        review.rename(held)
    try:
        console = helper.invoke(base, "saved", "diagnose", 300)
    finally:
        with base.locks():
            assert not review.exists()
            held.rename(review)
    receipt = helper.publish(base, "readout", OUT, [*sources, once, remote, console, OUT / "OWNED_CHILD"])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
