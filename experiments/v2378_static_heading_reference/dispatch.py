"""Freeze, launch, and verify the one new static tracking variant."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2378_static_heading_reference"
PREVIOUS = ROOT / "runs/v2330_static_terminal_alignment"
READOUT = ROOT / "runs/v2377_phase_methods_readout"
KEY = "east_west_aligned"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    latest_start = time.monotonic()+900
    while not (READOUT / "QUEUE_EXIT").is_file():
        live = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2377-methods-readout.service"])
        assert live.returncode == 0 and time.monotonic() < latest_start
        time.sleep(10)
    assert (READOUT / "QUEUE_EXIT").read_text().strip() == "0"
    spec = importlib.util.spec_from_file_location("phase_v2378_service", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    driver.OUT, driver.HERE, driver.WAVE = OUT, HERE, "phase-v2378-static-heading"
    base = driver.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    evidence = driver.receipt("phase-v2376-static-reverse-tracking")
    observed = ROOT / "runs/v2376_static_reverse_tracking/drive/RESULT.json"
    assert record.transport.sha(observed.read_bytes()) == base.read(evidence)["git_readback"]["files"][str(observed.relative_to(ROOT))]
    reference = driver.receipt("phase-v2330-east-west-aligned-reference")
    source_task = PREVIOUS / "TASKS.json"
    required = base.read(reference)
    assert record.transport.sha(source_task.read_bytes()) == required["git_readback"]["files"][str(source_task.relative_to(ROOT))]
    release = base.transport_api(f"{record.API}/releases/{required['release_id']}")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
    raw = record.get_bytes(asset, token)
    assert record.transport.sha(raw) == required["index_sha256"]
    index = json.loads(raw)
    source_dir = PREVIOUS / KEY / "REFERENCE/drive"
    assets = [source_dir / item for item in ("DECISIONS.jsonl", "vehicle/SETUP.json", "vehicle/INITIAL_STATE.npz")]
    members = {row["name"]: row for row in index["members"]}
    digests = {str(path.relative_to(ROOT)): members[str(path.relative_to(ROOT))]["sha256"] for path in assets}
    assert all(record.transport.sha((ROOT / name).read_bytes()) == value for name, value in digests.items())
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    binding = OUT / "ARCHIVED_INITIAL_INPUTS.json"
    record.save(binding, record.transport.encoded(digests))
    task, build = (OUT / name for name in ("TASKS.json", "BUILD.json"))
    record.save(task, record.transport.encoded({"tasks": {KEY: base.read(source_task)["tasks"][KEY]}}))
    record.save(build, (PREVIOUS / "BUILD.json").read_bytes())
    binary = ROOT / base.read(build)["binary_path"]
    assert record.transport.sha(binary.read_bytes()) == base.read(build)["binary_sha256"]
    modules = ROOT / "experiments"
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py")]
    source += [task, build, binary, evidence, observed, reference, binding]
    source += [modules / name for name in ("v2330_static_terminal_alignment/run_aligned.py", "v2330_static_terminal_alignment/paired_drive.py",
        "v2330_static_terminal_alignment/static_envelope_readout.py", "v2327_global_static_curvature_bank/run_bank.py",
        "v2326_global_static_bound_allocator/run_fixed.py", "v2325_global_static_common_guard/run_guarded.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze one guarded reverse static heading tracking reference")
        record.save(proof, record.transport.encoded(record.readback(source)))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = driver.invoke(base, "reverse", "preflight", 90)
        preflight = OUT / "PREFLIGHT.json"
        if not preflight.is_file() or not base.read(preflight)["passed"]:
            driver.publish(base, "entry", OUT / "ENTRY", [*source, proof, console, *([preflight] if preflight.is_file() else [])])
            return
        passed = OUT / "PREFLIGHT_READBACK.json"
        with base.locks():
            record.sync([preflight], "Verify the reverse reference first-frame complete-stop certificate")
            record.save(passed, record.transport.encoded(record.readback([preflight, *source])))
        drive_log = driver.invoke(base, "reverse", "drive", 720)
        scope = OUT / KEY / "REFERENCE"
        drive = scope / "drive"
        extra = [*source, proof, console, preflight, passed, drive_log]
        if (drive / "RESULT.json").is_file():
            audit_log = driver.invoke(base, "reverse", "audit", 720)
            extra.append(audit_log)
            extra += [drive / name for name in ("COMMON_GUARD_AUDIT.json", "CURVATURE_BANK_AUDIT.json", "HEADING_AUDIT.json")
                      if (drive / name).is_file()]
        driver.publish(base, "reference", scope, extra)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
