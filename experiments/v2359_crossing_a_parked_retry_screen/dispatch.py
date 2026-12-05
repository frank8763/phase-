"""Verify the prior pair, own the delayed parked-root screen, and seal it."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2359_crossing_a_parked_retry_screen"
TAG = "phase-v2359-crossing-a-parked-retry-screen-20261206"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2359_loader", ROOT / "experiments/v2347_crossing_causal_recovery_roots/dispatch.py")
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    base = loader.load("phase_v2359_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper = loader.load("phase_v2359_launch", ROOT / "experiments/v2337_dynamic_reference_certificates/dispatch.py")
    record = base.record
    parents = [helper.receipt(f"phase-v2357-crossing-a-pair-{arm}-20261206") for arm in ("short", "long")]
    for path in parents:
        receipt = base.read(path)
        assert receipt["verified_members"] > 0
        for name, sha in receipt["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    report = ROOT / "runs/v2357_crossing_a_paired_commitment/ASSIGNMENTS.json"
    assert base.read(report) == {"SHORT": "safety_refusal", "LONG": "safety_refusal"}
    prefix = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")] + [*parents, report]
    prefix += [ROOT / "experiments/v2345_crossing_causal_refuge_screen/screen.py"]
    with (OUT / "QUEUE.once").open("x") as file:
        file.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(prefix, "Freeze delayed A recovery checks inside the retained stopping interval")
        record.save(proof, record.transport.encoded(record.readback(prefix)))
        gate.rename(saved)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2359-parked-retry-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    result = OUT / "drive/RESULT.json"
    failed = not result.is_file()
    if failed:
        result = OUT / "drive/FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "PARKED_RETRY_SCREEN", "new_physical_steps": 0}))
    extras = [*prefix, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Causal complete-stop diagnostics at held A-route roots."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record delayed A recovery candidates and complete braking")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("Delayed recovery screen technical stop archived")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
