"""Run and archive one long-commitment evidence screen in Phase isolation."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2345_crossing_causal_refuge_screen"
TAG = "phase-v2345-crossing-causal-refuge-screen-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    helper = load("phase_v2345_launcher", ROOT / "experiments/v2337_dynamic_reference_certificates/dispatch.py")
    base = load("phase_v2345_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    parents = [helper.receipt(f"phase-{name}-20261206") for name in (
        "v2344-crossing-refuge-commitment", "v2337-dynamic-reference-certificates", "v2338-periodic-forecast-screen")]
    for parent in parents:
        proof = helper.read(parent)
        assert proof["verified_members"] > 0
        for path, expected in proof["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / path).read_bytes()) == expected, path
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")] + parents
    source += [ROOT / name for name in ("experiments/v2338_periodic_forecast_screen/periodic.py",
        "experiments/v2337_dynamic_reference_certificates/screen.py", "experiments/v2331_dynamic_axis_ablation/gates.py",
        "runs/v2337_dynamic_reference_certificates/drive/RESULT.json")]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate = ROOT / "REVIEW_PENDING"
    saved_gate = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the causal long-commitment qualification on four original states")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved_gate)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2345-refuge-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved_gate.rename(gate)

    path = OUT / "drive/RESULT.json"
    failed = not path.is_file()
    if failed:
        path = OUT / "drive/FAILURE.json"
        record.save(path, record.transport.encoded({"stage": "CAUSAL_REFUGE_SCREEN", "new_physical_steps": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Analytical causal commitment and full-stop screen on four recorded states."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([path, *extras], "Record the causal long-commitment qualification results")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The qualification entry failed; original console preserved")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
