"""Freeze the admitted independent layout and run all four paired methods."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
GRID = OUT / "grid"
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
REFERENCE = RUNS / "v2675_prospective_braked_reference_physical"
DYNAMIC = RUNS / "v2671_vertical_equal_long_four_methods"
KEY = "north_shifted_west_opening"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")
WAVE = "phase-v2678-prospective-static-four-methods"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_grid():
    ctl = ["systemctl", "--user"]
    unit = WAVE + "-grid"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "grid.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and process.is_file():
        ticks = process.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "GRID_OWNER").write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    journal = OUT / "grid.console"
    with journal.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    grid = GRID / "drive/PUBLIC_STATIC_GRID.json"
    assert grid.is_file(), "static grid binding did not complete"
    return [grid, journal, *([OUT / "GRID_OWNER"] if (OUT / "GRID_OWNER").is_file() else [])]


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 13800
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (QUALIFICATION, REFERENCE, DYNAMIC, RUNS / "v2677_vertical_shared_terminal_screen"):
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "grid.py", "static_policy.py", "run.py", "audit.py")]
    inherited = {}
    for scope, tag in ((QUALIFICATION, "phase-v2674-prospective-braked-reference-screen"),
                       (REFERENCE, "phase-v2675-prospective-braked-reference-physical"),
                       (DYNAMIC, "phase-v2671-vertical-equal-long-four-methods")):
        receipt = helper.receipt(tag + "-summary")
        path = scope / "SOURCE_READBACK.json"
        binder.bound_git(base, path, receipt)
        sources.extend((path, receipt))
        for name, sha in base.read(path)["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
    reference_receipt = helper.receipt("phase-v2675-prospective-braked-reference-physical-north-shifted-west-opening-physical")
    ref = REFERENCE / KEY / "drive"
    report = ref / "RESULT.json"
    for path in (report, *(ref / f"{name}.json" for name in AUDITS)):
        binder.bound_git(base, path, reference_receipt)
        assert base.read(path)["passed"]
        sources.append(path)
    assert base.read(report)["classification"] == "strict_arrival"
    sources.append(reference_receipt)
    zero_receipt = helper.receipt("phase-v2674-prospective-braked-reference-screen-north-shifted-west-opening-native-zero")
    zero = QUALIFICATION / KEY / "REFERENCE/drive"
    binder.bound_git(base, zero / "RESULT.json", zero_receipt)
    assert base.read(zero / "RESULT.json")["passed"]
    index = indexer.indexed_members(base, zero_receipt, token)
    for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb"):
        path = str((zero / "vehicle" / name).relative_to(ROOT))
        assert inherited.setdefault(path, index[path]) == index[path]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    public = QUALIFICATION / KEY / "PUBLIC_MAP.json"
    task = QUALIFICATION / KEY / "TASK.json"
    assert base.read(task)["layout_id"] == KEY and not base.read(task)["dynamic"]
    sources.extend((zero_receipt, zero / "RESULT.json", public, task, *build_grid()))

    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze four static methods on the independently verified prospective layout", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {method: {"classification": "unexecuted"} for method in METHODS}
    receipts = []
    for method in METHODS:
        if time.monotonic() + 2700 > deadline:
            break
        label = method.lower()
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / label
        drive = scope / "drive"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl", "CAUSAL_AUDIT.json",
                                           "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        receipts.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[method].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[method] = {**base.read(result), "release_id": base.read(receipt)["release_id"]}
        if states[method]["classification"] == "technical_censor":
            break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({"layout": KEY, "independent_static_validation_slots": 4, "arms": states}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, remote, *receipts])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
