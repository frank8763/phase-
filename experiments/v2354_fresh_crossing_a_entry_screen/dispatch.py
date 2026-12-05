"""Freeze the held-out first-frame check and record any staging failure."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2354_fresh_crossing_a_entry_screen"
TAG = "phase-v2354-fresh-crossing-a-entry-screen-20261206"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2354_loader",
        ROOT / "experiments/v2347_crossing_causal_recovery_roots/dispatch.py")
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    base = loader.load("phase_v2354_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper = loader.load("phase_v2354_launcher", ROOT / "experiments/v2337_dynamic_reference_certificates/dispatch.py")
    record = base.record
    parent = helper.receipt("phase-v2353-fresh-crossing-a-reference-20261206")
    verified = base.read(parent)
    assert verified["verified_members"] > 0
    for name, expected in verified["git_readback"]["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")] + [parent]
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the fresh A initial pose and measurement gate check")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2354-fresh-crossing-a-screen"
        helper.run_screen(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    result = OUT / "drive/RESULT.json"
    failed = not result.is_file()
    if failed:
        result = OUT / "drive/FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "FRESH_A_ENTRY_SCREEN", "new_physical_steps": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Shared causal initial observation qualification for the held-out A crossing."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record the held-out A shared causal measurement gate")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The held-out initial observation screen failed technically")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
