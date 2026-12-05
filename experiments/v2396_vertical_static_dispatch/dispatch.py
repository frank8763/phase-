"""Run the two unchanged vertical courses after the first queue's namespace error."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2396_vertical_static_dispatch"
PRIOR = RUNS / "v2395_vertical_static_comparison"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+9000
    modules = ROOT / "experiments"
    old = load("phase_v2396_registered_tasks", modules / "v2395_vertical_static_comparison/dispatch.py")
    helper = load("phase_v2396_service", modules / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(modules / "v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, "phase-v2396-vertical-static"
    invoke = helper.invoke
    helper.invoke = lambda base, task, stage, seconds: invoke(base, task.replace("_", "-"), stage, seconds)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1" and not (PRIOR / "OWNED_CHILD").exists()
    states = base.read(PRIOR / "ASSIGNMENTS.json")
    assert all(value == "unexecuted" for row in states.values() for value in row.values())
    old_source = modules / "v2395_vertical_static_comparison"
    failure = helper.publish(base, "launcher-failure", PRIOR, [PRIOR / name for name in (
        "QUEUE.once", "QUEUE_EXIT", "ASSIGNMENTS.json", "TASKS.json", "BUILD.json", "LAUNCH_FAILURE.console")] +
        [old_source / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")])
    geometry = RUNS / "v2394_north_south_static_course/drive/RESULT.json"
    prior = helper.receipt("phase-v2394-vertical-course-readout")
    proof = base.read(prior)
    key = str(geometry.relative_to(ROOT))
    assert record.transport.sha(geometry.read_bytes()) == proof["git_readback"]["files"][key]
    assert base.read(PRIOR / "TASKS.json")["tasks"] == {item["task"]["task_id"]: item["task"] for item in base.read(geometry)["cases"]}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    tasks, build = (OUT / name for name in ("TASKS.json", "BUILD.json"))
    record.save(tasks, (PRIOR / "TASKS.json").read_bytes())
    record.save(build, (PRIOR / "BUILD.json").read_bytes())
    binary = ROOT / base.read(build)["binary_path"]
    assert record.transport.sha(binary.read_bytes()) == base.read(build)["binary_sha256"]
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")] + [failure, prior, geometry, tasks, build, binary]
    source += [old_source / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    source += [modules / name for name in ("v2330_static_terminal_alignment/run_aligned.py", "v2330_static_terminal_alignment/paired_drive.py",
                 "v2327_global_static_curvature_bank/run_bank.py", "v2326_global_static_bound_allocator/run_fixed.py")]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, next(iter(states)), "REFERENCE-preflight", 90)
        first = OUT / "PREFLIGHT.json"
        if not first.is_file() or not base.read(first)["passed"]:
            helper.publish(base, "preflight", OUT / "ENTRY", [*source, console])
            return
        proof = OUT / "SOURCE_READBACK.json"
        with base.locks():
            record.sync([*source, first], "Freeze vertical static references and original four-way control policy")
            record.save(proof, record.transport.encoded(record.readback([*source, first])))
        old.OUT = OUT
        for task, rows in states.items():
            if not old.run_route(base, helper, task, rows, [tasks, proof, HERE / "PROTOCOL.md"], deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"directions": states, "new_formal_tasks": 0}))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", tasks, proof])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
