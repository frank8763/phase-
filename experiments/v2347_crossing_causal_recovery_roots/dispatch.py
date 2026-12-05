"""Freeze and archive the causal recovery root screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2347_crossing_causal_recovery_roots"
TAG = "phase-v2347-crossing-causal-recovery-roots-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper = load("phase_v2347_launch", ROOT / "experiments/v2337_dynamic_reference_certificates/dispatch.py")
    base = load("phase_v2347_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    prior = [helper.receipt(f"phase-{name}-20261206") for name in ("v2346-crossing-certified-refuge-branch",
        "v2335-visible-b-rp-ccr-axis", "v2332-visible-b-alt-rp-ccr-axis")]
    assert all(helper.read(path)["verified_members"] > 0 for path in prior)
    for parent in prior:
        for path, expected in helper.read(parent)["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / path).read_bytes()) == expected, path
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")] + prior
    source += [ROOT / "experiments/v2345_crossing_causal_refuge_screen/screen.py"]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate = ROOT / "REVIEW_PENDING"
    saved_gate = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the recovery-root qualification on the causal archives")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved_gate)
    try:
        helper.OUT, helper.HERE, helper.UNIT = OUT, HERE, "phase-v2347-causal-root-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved_gate.rename(gate)

    result = OUT / "drive/RESULT.json"
    failed = not result.is_file()
    if failed:
        result = OUT / "drive/FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "CAUSAL_ROOT_SCREEN", "new_physical_steps": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Long and short full-stop certification using two previously recorded causal stops."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record long-commitment certificates from actual causal recovery roots")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The recovery-root screen did not complete; its console is archived")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
