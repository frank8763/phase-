"""Bind three physical restart anchors to the same forward continuation rule."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
SCREEN = RUNS / "v2661_staggered_common_shift_screen"
PREVIOUS = RUNS / "v2659_staggered_static_matched_full"
WAVE = "phase-v2662-staggered-matched-forward-continuation"
ARMS = {"rpp": "RPP", "dwa-signed": "DWA-SIGNED-SAMPLER", "mppi": "MPPI-FIRST-ADMITTED-OF-12"}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SCREEN, PREVIOUS, RUNS / "v2658_staggered_rpccr_terminal_physical"):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    receipt = helper.receipt("phase-v2661-staggered-common-shift-screen-readout")
    manifest = SCREEN / "SOURCE_READBACK.json"
    output = SCREEN / "drive/RESULT.json"
    for path in (manifest, output):
        binder.bound_git(base, path, receipt)
    screened = base.read(output)["methods"]
    assert screened["rpccr"]["selected"]["eligible"]
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend((receipt, output, manifest))
    include = []
    for arm in ARMS:
        archived = helper.receipt(f"phase-v2659-staggered-static-matched-full-{arm}-physical")
        scope = PREVIOUS / arm / "drive"
        for name in ("NATIVE_DECISIONS.jsonl", "SIGNED_BLOCKS.jsonl", "RESULT.json", "REPLAY.json", "CAUSAL_AUDIT.json"):
            path = scope / name
            binder.bound_git(base, path, archived)
            sources.append(path)
        sources.append(archived)
        if screened[arm]["selected"] is not None and screened[arm]["selected"]["eligible"]:
            include.append(arm)
    assert include

    inherited = base.read(manifest)["files"]
    for file, sha in inherited.items():
        assert binder.digest(record, ROOT / file) == sha, file
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sorted(set(sources)), "Freeze matched physical forward continuation from the audited stops", remote, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    for arm in include:
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, arm, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / arm
        names = ("SIGNED_BLOCKS.jsonl", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl", "NATIVE_DECISIONS.jsonl",
                 "FORWARD_DECISIONS.jsonl", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "SOURCE_MANIFEST.json")
        extra = [scope / "drive" / name for name in names if (scope / "drive" / name).is_file()]
        proof = helper.publish(base, f"{arm}-physical", scope, [*set(sources), remote, console, OUT / "OWNED_CHILD", *extra])
        result = scope / "drive/RESULT.json"
        for path in [result, *extra]:
            binder.bound_git(base, path, proof)
        assert base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
