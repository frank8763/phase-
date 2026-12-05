"""Freeze and publish the prospective trigger check."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2349_causal_commitment_trigger"
TAG = "phase-v2349-causal-commitment-trigger-20261206"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2349_loader",
        ROOT / "experiments/v2347_crossing_causal_recovery_roots/dispatch.py")
    recovery = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recovery)
    base = recovery.load("phase_v2349_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper = recovery.load("phase_v2349_launcher", ROOT / "experiments/v2337_dynamic_reference_certificates/dispatch.py")
    record = base.record
    parents = [helper.receipt(f"phase-{name}-20261206") for name in (
        "v2348-causal-parked-crossing-branch", "v2347-crossing-causal-recovery-roots")]
    for parent in parents:
        receipt = base.read(parent)
        assert receipt["verified_members"] > 0
        for path, expected in receipt["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / path).read_bytes()) == expected, path
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")] + parents
    source += [ROOT / "experiments/v2347_crossing_causal_recovery_roots/screen.py"]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    review, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert review.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze a causal trigger for the full-stop long commitment")
        record.save(proof, record.transport.encoded(record.readback(source)))
        review.rename(saved)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2349-causal-trigger-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not review.exists()
            saved.rename(review)
    result = OUT / "drive/RESULT.json"
    failed = not result.is_file()
    if failed:
        result = OUT / "drive/FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "CAUSAL_TRIGGER_SCREEN", "new_physical_steps": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Chronological causal trigger verification on two archived complete histories."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record the first admissible long-commitment triggers")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The trigger verification process failed; original console archived")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
