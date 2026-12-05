"""Publish the shifted course screens and run two independent reference witnesses."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2381_shifted_crossing_references"
NO_TRACK = RUNS / "v2380_unobserved_start_hold"
SPATIAL = RUNS / "v2379_dynamic_crossing_location"
WAIT_FOR = RUNS / "v2378_static_heading_reference"
KEY = "visible_crossing_B"


def publish_screen(base, driver, path, namespace, label):
    assert (path / "QUEUE_EXIT").read_text().strip() == "0"
    code = ROOT / "experiments" / namespace
    source = [code / "PROTOCOL.md", code / "screen.py", path / "QUEUE.once", path / "OWNED_CHILD"]
    return driver.publish(base, label, path, [*source, path / "drive/RESULT.json"])


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_until = time.monotonic()+1200
    while not (WAIT_FOR / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2378-static-heading.service"])
        assert active.returncode == 0 and time.monotonic() < wait_until
        time.sleep(10)
    spec = importlib.util.spec_from_file_location("phase_v2381_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    driver.OUT, driver.HERE, driver.WAVE = OUT, HERE, "phase-v2381-shifted-crossing"
    base = driver.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    spatial_receipt = publish_screen(base, driver, SPATIAL, "v2379_dynamic_crossing_location", "location-screen")
    hold_receipt = publish_screen(base, driver, NO_TRACK, "v2380_unobserved_start_hold", "hold-screen")
    location_file, strip_file = (path / "drive/RESULT.json" for path in (SPATIAL, NO_TRACK))
    conditions = base.read(location_file)["registered_conditions"]
    assert [item["crossing_shift_m"] for item in conditions] == [-.30, .30]
    geometries = base.read(strip_file)
    assert geometries["public_actor_center_x_limits_m"] == [-2.8, -2.1]
    assert all(item["fixed_pose_above_predictive_floor"] for item in geometries["checks"])
    modules = ROOT / "experiments"
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    source += [location_file, strip_file, spatial_receipt, hold_receipt]
    source += [modules / name for name in ("v2299_visible_crossing_reference/run.py", "v2299_visible_crossing_reference/scene.py",
        "v2299_visible_crossing_reference/audit.py", "v2357_crossing_a_paired_commitment/run.py")]
    archived = RUNS / "v2368_b_prospective_pair/ANCHORS.json"
    archive_receipt = driver.receipt("phase-v2368-b-pair-short")
    assert record.transport.sha(archived.read_bytes()) == base.read(archive_receipt)["git_readback"]["files"][str(archived.relative_to(ROOT))]
    targets = base.read(archived)
    for name, digest in targets.items():
        if "/REFERENCE/drive/vehicle/" in name:
            assert record.transport.sha((ROOT / name).read_bytes()) == digest
    source += [archived, archive_receipt]
    deadline = time.monotonic()+2700
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    result = {name: {"reference": "unexecuted", "first_track": None} for name in ("minus30", "plus30")}
    with base.locks():
        record.sync(source, "Freeze the two shifted physical reference courses and public stationary hold")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    closures = []
    try:
        log = driver.invoke(base, "entry", "preflight", 120)
        first = OUT / "PREFLIGHT.json"
        if not first.is_file() or not base.read(first)["passed"]:
            driver.publish(base, "entry", OUT / "ENTRY", [*source, proof, log, *([first] if first.is_file() else [])])
            return
        for name, advertised in zip(result, conditions, strict=True):
            if time.monotonic()+1020 > deadline:
                break
            task = advertised["reference_task"]
            assert task["seed"] == 10060102
            assert advertised["actor_sweep_static_lower_m"] >= .15 and advertised["actor_sweep_junction_lower_m"] >= .15
            case = OUT / name
            case.mkdir(exist_ok=False)
            task_file = case / "TASKS.json"
            record.save(task_file, record.transport.encoded({"tasks": {KEY: task}}))
            case_source = [*source, first, task_file]
            case_proof = case / "SOURCE_READBACK.json"
            with base.locks():
                record.sync(case_source, f"Freeze the shifted crossing {name} physical reference")
                record.save(case_proof, record.transport.encoded(record.readback(case_source)))
            scope = case / KEY / "REFERENCE"
            result[name]["reference"] = "technical_censor"
            reference_log = driver.invoke(base, name, "reference", 720)
            receipt = driver.publish(base, f"{name}-reference", scope, [*case_source, case_proof, reference_log])
            closures.append(receipt)
            status = driver.qualify_reference(base, scope / "drive")
            result[name]["reference"] = status
            if status != "arrival":
                break
            observation = case / "OBSERVATION"
            (observation / "drive").mkdir(parents=True, exist_ok=False)
            audit_log = driver.invoke(base, name, "observation", 180)
            observation_proof = driver.publish(base, f"{name}-observation", observation, [receipt, case_proof, audit_log])
            closures.append(observation_proof)
            report = observation / "drive/RESULT.json"
            if report.is_file():
                result[name]["first_track"] = base.read(report)["first_causal_track_native"]
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(result))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True, exist_ok=False)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"references": result, "new_candidates": 0, "new_formal_tasks": 0}))
    driver.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *closures])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
