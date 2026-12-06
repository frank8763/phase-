"""Bind the unchanged static maps for a pose-aware signed search."""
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
WAVE = "phase-v2633-static-signed-pose-goal-geometry"
ACTIVE = RUNS / "v2632_mppi_route_context_repeatability"
FAILED = RUNS / "v2631_static_signed_pose_goal_geometry"
DIAGNOSIS = RUNS / "v2628_heldout_static_signed_geometry"
SCOPES = {"north_offset_gate": RUNS / "v2512_heldout_map_registration",
          "staggered_partition": RUNS / "v2517_heldout_layout_extension"}
TAGS = {"north_offset_gate": "phase-v2512-heldout-map-registration-readout",
        "staggered_partition": "phase-v2517-heldout-layout-extension-readout"}
PLANNER = EXP / "v2394_north_south_static_course/screen.py"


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
    while not (ACTIVE / "QUEUE_EXIT").is_file():
        if subprocess.run(ctl + ["is-active", "--quiet",
                                 "phase-v2632-mppi-route-context-repeatability.service"]).returncode:
            raise RuntimeError("The active analytical wave has no terminal queue record")
        time.sleep(10)
    for path in SCOPES.values():
        assert (path / "QUEUE.once").is_file()
        closed(path)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")]
    sources.extend((PLANNER, EXP / "v855_renewal_worker/exact_footprint.py", EXP / "v2282_paired_long_horizon/prepare_route.py"))
    closed(DIAGNOSIS)
    assert (FAILED / "QUEUE_EXIT").read_text().strip() == "1"
    assert not (FAILED / "QUEUE.once").exists() and not (FAILED / "OWNED_CHILD").exists()
    failure_console = FAILED / "ENTRY_FAILURE.console"
    assert "NameError: name 'verify_closed' is not defined" in failure_console.read_text()
    assert (HERE / "screen.py").read_bytes() == (EXP / FAILED.name / "screen.py").read_bytes()
    sources.extend((failure_console, FAILED / "QUEUE_EXIT", EXP / FAILED.name / "dispatch.py"))
    original_diagnosis = helper.receipt("phase-v2628-heldout-static-signed-geometry-readout")
    certificate = DIAGNOSIS / "drive/RESULT.json"
    binder.bound_git(base, certificate, original_diagnosis)
    sources.extend((original_diagnosis, certificate))
    assert not any(row["admitted_whole_pose"] for row in base.read(certificate)["cases"].values())
    inherited = {}
    for label, scope in SCOPES.items():
        original = helper.receipt(TAGS[label])
        source = scope / "drive/RESULT.json"
        binder.bound_git(base, source, original)
        sources.extend((original, source))
        row, = [case for case in base.read(source)["cases"] if case["task"]["task_id"] == label]
        assert row["status"] == "NO_QUALIFIED_ROUTE_IN_BOUND"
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
        freeze(base, record, [*sources, once], "Freeze full-pose signed route search with continuous edge admission", remote, inherited)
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
        subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "360s", *command], check=True)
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
