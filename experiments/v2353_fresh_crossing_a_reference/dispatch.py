"""Own, record and verify the held-out A reference wave."""
from datetime import datetime, timezone
import importlib.util
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2353_fresh_crossing_a_reference"
SCOPE = OUT / "visible_crossing_A/REFERENCE"
TAG = "phase-v2353-fresh-crossing-a-reference-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior = load("phase_v2353_owned_service", ROOT / "experiments/v2351_online_causal_refuge/dispatch.py")
    base = load("phase_v2353_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    receipts = [ROOT / "runs" / f"phase-{tag}-transport/REMOTE_CLOSURE.json" for tag in (
        "v2299-visible-crossing-a-20261205", "v2352-online-entry-trace-validation-20261206")]
    for path in receipts:
        proof = base.read(path)
        assert proof["verified_members"] > 0
        for name, expected in proof["git_readback"]["files"].items():
            assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    geometry_path = ROOT / "runs/v2297_crossing_feasibility/VISIBLE_CROSSING.json"
    parent = ROOT / "runs/v2299_visible_crossing_reference/TASKS.json"
    task = base.read(parent)["tasks"]["visible_crossing_A"]
    geometry = next(row for row in base.read(geometry_path)["cases"] if row["id"] == task["task_id"])
    witness = next(row for row in geometry["geometrically_admitted_timing_pairs"] if math.isclose(row["phase_rad"], 3*math.pi/2))
    assert witness["witness_wait_s"] == task["oracle_wait_s"] == 30.
    assert witness["geometry_lower_m_with_half_s_wait_uncertainty"] >= .15
    assert task["phase"] == math.pi/2
    task.update(phase=witness["phase_rad"], nominal_clearance_lower_m=witness["geometry_lower_m_with_half_s_wait_uncertainty"])
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    tasks = OUT / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {task["task_id"]: task},
        "geometry_parent_sha256": record.transport.sha(geometry_path.read_bytes()),
        "task_parent_sha256": record.transport.sha(parent.read_bytes())}))
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")] + [tasks, parent, geometry_path, *receipts]
    source += [ROOT / name for name in ("experiments/v2299_visible_crossing_reference/run.py",
        "experiments/v2299_visible_crossing_reference/scene.py", "experiments/v2299_visible_crossing_reference/audit.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the independent A reverse-phase physical reference")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        prior.HERE, prior.OUT, prior.UNIT = HERE, OUT, "phase-v2353-fresh-crossing-a-drive"
        console = prior.drive(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    drive = SCOPE / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
        record.save(drive / "FAILURE.json", record.transport.encoded({"stage": "REFERENCE_NO_TERMINAL_RECORD"}))
    evidence = [drive / name for name in (*base.NAMES, "ACTOR_AUDIT.json") if (drive / name).is_file()]
    extras = [*source, proof, console]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Fresh-phase A physical reference with complete record, replay and actor audit."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the held-out A reverse-phase reference")
        record.transport.api = scoped
        record.archive(SCOPE, TAG, extra=evidence+extras)
    assert (drive / "RESULT.json").is_file() and (drive / "ACTOR_AUDIT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
