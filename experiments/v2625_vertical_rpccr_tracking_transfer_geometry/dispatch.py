"""Bind both audited RP-CCR stops for a geometry transfer check."""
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
WAVE = "phase-v2625-vertical-rpccr-tracking-transfer-geometry"
PARENT = RUNS / "v2599_vertical_native_matched_commitment"
TRANSFER = RUNS / "v2623_vertical_preentry_tracking_physical"
TASKS = RUNS / "v2580_vertical_reserved_route_dynamic_transfer"
PLANNER = EXP / "v2394_north_south_static_course/screen.py"
ROOTS = {"east": 17315, "west": 12515}


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    ctl = ["systemctl", "--user"]
    for path in (PARENT, TRANSFER, TASKS):
        assert (path / "QUEUE.once").is_file()
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    sources.extend((PLANNER, EXP / "v855_renewal_worker/exact_footprint.py", EXP / "v2282_paired_long_horizon/prepare_route.py"))
    transfer = helper.receipt("phase-v2623-vertical-preentry-tracking-physical-physical")
    measurement = TRANSFER / "drive/RESULT.json"
    assert binder.bound_git(base, measurement, transfer)
    assert base.read(measurement)["classification"] == "strict_arrival"
    sources.extend((transfer, measurement))
    inherited = {}
    for phase, native in ROOTS.items():
        original = helper.receipt(f"phase-v2599-vertical-native-matched-commitment-{phase}-rp-ccr-physical")
        task_receipt = helper.receipt(f"phase-v2580-vertical-reserved-route-dynamic-transfer-horizontal-{phase}-limit")
        drive = PARENT / f"{phase}-rp-ccr/drive"
        task = TASKS / f"horizontal_{phase}_limit/TASK.json"
        reports = [drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        for receipt, paths in ((original, reports), (task_receipt, [task])):
            sources.extend((receipt, *paths))
            for path in paths:
                binder.bound_git(base, path, receipt)
        assert all(base.read(path)["passed"] for path in reports)
        result = base.read(reports[0])
        assert result["physical_steps"] == native and result["stop_native"] == 2200
        assert result["classification"] == "other_nonarrival"
        indexed = indexer.indexed_members(base, original, token)
        for filename in ("SETUP.json", "NATIVE_TRACE.npz"):
            path = drive / "vehicle" / filename
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == indexed[relative]
            inherited[relative] = indexed[relative]
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    original_api = record.transport.api

    def retry_blob_read(route, *, value=None):
        for attempt in range(4):
            try:
                return original_api(route, value=value)
            except RuntimeError as error:
                retryable = any(code in str(error) for code in ("EOF", "HTTP 502", "HTTP 503", "HTTP 504"))
                if value is not None or "/git/blobs/" not in route or attempt == 3 or not retryable:
                    raise
                time.sleep(2 ** attempt)

    record.transport.api = retry_blob_read
    try:
        freeze(base, record, [*sources, once], "Freeze two RP-CCR measured routes for fixed tracker transfer", remote, inherited)
    finally:
        record.transport.api = original_api
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    owner = OUT / "OWNED_CHILD"
    unit = WAVE + "-geometry"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        command = [*base.service_environment()[:-1], str(HERE / "screen.py")]
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s", *command], check=True)
        pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
        stat = Path(f"/proc/{pid}/stat")
        if pid.isdecimal() and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            owner.write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run(ctl + ["is-active", "--quiet", unit]).returncode == 0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    receipt = helper.publish(base, "readout", OUT, [*sources, once, remote, console, owner])
    result = OUT / "drive/RESULT.json"
    binder.bound_git(base, result, receipt)
    assert base.read(result)["completed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
