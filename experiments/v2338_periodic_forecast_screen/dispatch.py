"""Freeze and execute one saved-data periodic-forecast comparison."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2338_periodic_forecast_screen"
BASE = ROOT / "experiments/v2337_dynamic_reference_certificates"
TAG = "phase-v2338-periodic-forecast-screen-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper = load("phase_v2338_phase_launcher", BASE / "dispatch.py")
    parent = helper.receipt("phase-v2337-dynamic-reference-certificates-20261206")
    old_result = ROOT / "runs/v2337_dynamic_reference_certificates/drive/RESULT.json"
    readback = helper.read(parent)
    assert readback["verified_members"] > 0
    base = load("phase_v2338_verified_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    for name, expected in readback["git_readback"]["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected
    drive = OUT / "drive"
    drive.mkdir(exist_ok=False)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [HERE / name for name in ("PROTOCOL.md", "periodic.py", "screen.py", "dispatch.py")]
    source += [parent, old_result, BASE / "screen.py"]
    proof = OUT / "SOURCE_READBACK.json"
    gate = ROOT / "REVIEW_PENDING"
    saved_gate = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the bounded periodic outer-model diagnosis")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved_gate)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2338-periodic-certificate-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved_gate.rename(gate)

    result = drive / "RESULT.json"
    failed = not result.is_file()
    if failed:
        result = drive / "FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "PERIODIC_FORECAST_SCREEN", "new_physical_steps": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Periodic outer forecast diagnosis from previously recorded causal inputs."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record the periodic forecast certificate comparison")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The periodic screen failed; the recorded console is archived")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
