"""Freeze and own the revised A reference, then verify its remote evidence."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2356_crossing_a_visible_reference"
SCOPE = OUT / "visible_crossing_A/REFERENCE"
TAG = "phase-v2356-crossing-a-visible-reference-20261206"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    base = load("phase_v2356_storage", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper = load("phase_v2356_launcher", ROOT / "experiments/v2351_online_causal_refuge/dispatch.py")
    record = base.record
    predecessor = ROOT / "runs/phase-v2355-crossing-a-visible-start-20261206-transport/REMOTE_CLOSURE.json"
    screen = ROOT / "runs/v2355_crossing_a_visible_start/drive/RESULT.json"
    verified = base.read(predecessor)
    assert verified["verified_members"] > 0
    for key, expected in verified["git_readback"]["files"].items():
        assert record.transport.sha((ROOT / key).read_bytes()) == expected, key
    selected = base.read(screen)["selected_task"]
    assert selected["task_id"] == "visible_crossing_A" and selected["stop_native"] == 2200
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    tasks = OUT / "TASKS.json"
    record.save(tasks, record.transport.encoded({"tasks": {selected["task_id"]: selected},
        "source_sha256": record.transport.sha(screen.read_bytes())}))
    source = [HERE / item for item in ("PROTOCOL.md", "run.py", "dispatch.py")] + [predecessor, screen, tasks]
    source += [ROOT / "experiments/v2299_visible_crossing_reference" / item for item in ("run.py", "scene.py", "audit.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the physical reference at the selected visible A start")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        helper.HERE, helper.OUT, helper.UNIT = HERE, OUT, "phase-v2356-crossing-a-visible-drive"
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
            value["body"] = "Full physical reference at the redesigned A start and its actual measurements."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([*evidence, *extras], "Record the visible-start A crossing physical reference")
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
