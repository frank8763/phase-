"""Verify the measured static references and dispatch the fixed CPU4 screen."""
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
REGISTRATION = HERE / "REGISTRATION.json"
PARENT = RUNS / "v2729_new_layout_audit_continuation"
PARENT_WAVE = "phase-v2729-new-layout-audit-continuation"
SOUTH = "south_opening_positive_offset"
WAVE = "phase-v2730-new-layout-actor-geometry"
UNIT = WAVE + "-geometry"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while not (PARENT / "QUEUE_EXIT").is_file():
        if subprocess.run([*ctl, "is-active", "--quiet", PARENT_WAVE]).returncode:
            assert (PARENT / "QUEUE_EXIT").is_file(), "Static references lack an owned terminal ledger"
            break
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    def verified(path, receipt, indexed):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == indexed[name]
        return base.read(path)

    parent_proof = helper.receipt(PARENT_WAVE + "-summary")
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    ledger = verified(summary, parent_proof, indexer.indexed_members(base, parent_proof, token))["layouts"]
    cases = base.read(REGISTRATION)["cases"]
    assert len(ledger) == len(cases) == len({row["layout"] for row in cases}) == 4
    once, source_proof, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    inputs, entries = {}, {}
    sources = [REGISTRATION, summary, parent_proof, PARENT / "QUEUE_EXIT", PARENT / "OWNED_CHILD",
               EXP / "v2370_b_phase_reference_geometry/screen.py",
               EXP / "v2727_new_layout_native_qualification/transport_recovery.py",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py"))]
    for case in cases:
        key = case["layout"]
        state = ledger[key]
        entries[key] = {"classification": state["classification"]}
        if state["classification"] != "strict_arrival":
            continue
        label = key.replace("_", "-")
        recovered = key == SOUTH
        tag = f"{PARENT_WAVE}-{label}-{'saved-audit' if recovered else 'physical'}"
        receipt = helper.receipt(tag)
        assert base.read(receipt)["release_id"] == state["release_id"]
        indexed = indexer.indexed_members(base, receipt, token)
        drive = PARENT / key / "drive"
        result = verified(drive / "RESULT.json", receipt, indexed)
        assert result["passed"] and result["classification"] == "strict_arrival" and result["stop_native"] == 2200
        sources.extend((receipt, drive / "RESULT.json"))
        for name in ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            path = drive / name
            value = verified(path, receipt, indexed)
            assert value["passed"] and value["physical_steps"] == result["physical_steps"]
            sources.append(path)
        if recovered:
            receipt = helper.receipt(f"phase-v2728-new-layout-physical-references-{label}-physical")
            indexed = indexer.indexed_members(base, receipt, token)
            drive = RUNS / "v2728_new_layout_physical_references" / key / "drive"
            sources.append(receipt)
        for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json"):
            path = drive / name
            value = verified(path, receipt, indexed)
            assert value["passed"] and value["replay_native"] == result["physical_steps"]
            sources.append(path)
        vehicle = drive / "vehicle"
        entries[key]["vehicle"] = str(vehicle.relative_to(ROOT))
        for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz"):
            path = vehicle / name
            relative = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == indexed[relative]
            inputs[relative] = indexed[relative]
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    entry_path = OUT / "REFERENCES.json"
    record.save(entry_path, record.transport.encoded(entries))
    sources.extend((once, entry_path))
    freeze(base, record, sources, "Freeze four independent layout actor crossings and measured geometry inputs",
           source_proof, inputs)

    (OUT / "drive").mkdir()
    conda = "/home/linghu/miniconda3/envs/mk_mujoco/bin/python"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", UNIT, "150s",
                    conda, "-B", str(HERE / "screen.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    with owner.open("x") as stream:
        if pid.isdecimal() and process.is_file():
            ticks = process.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            stream.write(f"{UNIT} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    assert result.is_file() and len(base.read(result)["cases"]) == 4
    receipt = helper.publish(base, "readout", OUT, [*sources, source_proof, console, owner])
    binder.bound_git(base, result, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
