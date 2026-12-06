"""Freeze and archive each geometry-admitted native-zero layout."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2518-heldout-layout-native-admission"
PRIOR = RUNS / "v2517_heldout_layout_extension"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 7550
    marker = PRIOR / "QUEUE_EXIT"
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2517-heldout-layout-extension"]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PRIOR)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    source_tag = "phase-v2517-heldout-layout-extension-readout"
    receipt = helper.receipt(source_tag)
    geometry = PRIOR / "drive/RESULT.json"
    binder.bound_git(base, geometry, receipt)
    cases = base.read(geometry)["cases"]
    assert [row["task"]["task_id"] for row in cases] == ["staggered_partition", "vertical_offset_corridor"]
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, geometry, receipt, *(HERE / name for name in ("PROTOCOL.md","dispatch.py","run.py"))]
    source.append(EXP / "v2513_heldout_map_native_admission/scene.py")
    source += [EXP / name for name in (
        "v855_renewal_worker/KNOWN_FIELD.json", "v855_renewal_worker/factory.py",
        "v855_renewal_worker/arena.py", "v855_renewal_worker/scene_sensors.py",
        "v858_nav2_verified/vehicle.py", "v858_nav2_verified/model_patch.py",
        "v2330_static_terminal_alignment/paired_drive.py",
    )]
    states = {}
    for row in cases:
        task_id = row["task"]["task_id"]
        states[task_id] = {"geometry": row["status"], "native_zero_status": "unexecuted"}
        if row["status"] != "PLANNED_FULL_POSE":
            continue
        assert row["continuous_clearance_m"] >= .30
        scope = OUT / task_id
        scope.mkdir()
        for name, value in (("TASK.json", row["task"]), ("PUBLIC_MAP.json", row["public_map"])):
            path = scope / name
            record.save(path, record.transport.encoded(value))
            source.append(path)
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze registered layout physics and native-zero verification", frozen)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    publications = []
    try:
        for row in cases:
            task_id = row["task"]["task_id"]
            if row["status"] != "PLANNED_FULL_POSE":
                continue
            scope = OUT / task_id / "REFERENCE"
            console = helper.invoke(base, task_id.replace("_","-"), "measure", 150)
            layout_proof = scope / "drive/vehicle/HELDOUT_LAYOUT_BINDING.json"
            named = [*source, frozen, console]
            if layout_proof.is_file():
                named.append(layout_proof)
            published = helper.publish(base, task_id.replace("_","-") + "-native-zero", scope, named)
            publications.append(published)
            result = scope / "drive/RESULT.json"
            states[task_id]["release_id"] = base.read(published)["release_id"]
            if result.is_file():
                binder.bound_git(base, result, published)
                states[task_id]["native_zero_status"] = "admitted" if base.read(result)["passed"] else "technical_censor"
            else:
                states[task_id]["native_zero_status"] = "technical_censor"
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({
        "layouts": states, "new_physical_steps": 0, "new_formal_outcomes": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", summary, [*source, frozen, *publications,
                                             *([owner] if owner.is_file() else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
