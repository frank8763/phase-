"""Verify the second A design fixture through isolated physical execution."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2362_crossing_a_second_visible_reference"
SCOPE = OUT / "visible_crossing_A/REFERENCE"
TAG = "phase-v2362-crossing-a-second-visible-reference-20261206"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2362_loader", ROOT / "experiments/v2356_crossing_a_visible_reference/dispatch.py")
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    base = loader.load("phase_v2362_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper = loader.load("phase_v2362_drive", ROOT / "experiments/v2351_online_causal_refuge/dispatch.py")
    record = base.record
    receipt = ROOT / "runs/phase-v2355-crossing-a-visible-start-20261206-transport/REMOTE_CLOSURE.json"
    design = ROOT / "runs/v2355_crossing_a_visible_start/drive/RESULT.json"
    old = base.read(receipt)
    assert old["verified_members"] > 0
    assert record.transport.sha(design.read_bytes()) == old["git_readback"]["files"][str(design.relative_to(ROOT))]
    result = base.read(design)
    selection = [row for row in result["screened"] if row["geometrically_eligible"]][1]
    assert selection["start_xy"] == [-4., -1.92]
    task = result["selected_task"].copy()
    start, goal = selection["start_xy"], selection["goal_xy"]
    count = round((goal[0]-start[0])/.025)
    path = [[start[0]-.3+idx*(goal[0]-start[0])/count, start[1], 0.] for idx in range(count+1)]
    task.update(start_xy=start, goal_xy=goal, path=path, nominal_clearance_lower_m=selection["fixed_wait_reference_lower_m"])
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    tasks = OUT / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {"visible_crossing_A": task}, "fixed_design_rank": 2,
        "geometry_readback_sha256": record.transport.sha(design.read_bytes())}))
    source = [HERE / item for item in ("PROTOCOL.md", "run.py", "dispatch.py")] + [tasks, receipt, design]
    source += [ROOT / "experiments/v2299_visible_crossing_reference" / item for item in ("run.py", "scene.py", "audit.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the second preregistered A start as a separate physical reference")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2362-second-visible-reference-drive"
        console = helper.drive(base)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    drive = SCOPE / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / item).is_file() for item in ("RESULT.json", "FAILURE.json")):
        record.save(drive / "FAILURE.json", record.transport.encoded({"stage": "REFERENCE_NO_TERMINAL_RECORD"}))
    evidence = [drive / item for item in (*base.NAMES, "ACTOR_AUDIT.json") if (drive / item).is_file()]
    extras = [*source, proof, console]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Full physical reference on a distinct pre-screened A opening condition."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the second A reference and its full stopping evidence")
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
