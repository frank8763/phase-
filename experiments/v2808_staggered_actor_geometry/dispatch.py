"""Bind the new audited physical reference to the fixed actor geometry."""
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
PARENT = RUNS / "v2807_staggered_static_reference"
PARENT_WAVE = "phase-v2807-staggered-static-reference"
WAVE = "phase-v2808-staggered-actor-geometry"
REGISTRATION = HERE / "REGISTRATION.json"
GEOMETRY_SOURCE = EXP / "v2730_new_layout_actor_geometry/screen.py"
KEY = "north_staggered_opening_negative_offset"
CTL = ["systemctl", "--user"]


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end = time.monotonic() + 2900
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    registered, inputs, once, owner = (OUT / name for name in ("REGISTERED_SOURCE.json", "SOURCE_READBACK.json", "QUEUE.once", "OWNED_CHILD"))
    sources = [REGISTRATION, GEOMETRY_SOURCE, EXP / "v2370_b_phase_reference_geometry/screen.py",
               HERE / "PROTOCOL.md", HERE / "dispatch.py", HERE / "run.py"]
    final_cpu2 = PARENT / KEY / "drive"
    while subprocess.run([*CTL, "is-active", "--quiet", PARENT_WAVE]).returncode == 0:
        if time.monotonic() >= end:
            raise TimeoutError("The registered static reference did not close")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    freeze(base, record, sources, "Register the fixed two-phase actor on the new staggered layout", registered)
    parent = helper.receipt(PARENT_WAVE + "-summary")
    ledger = PARENT / "SUMMARY/drive/RESULT.json"
    binder(base, indexer, token, parent, [ledger])
    row = base.read(ledger)["layouts"][KEY]
    inherited = dict(base.read(registered)["files"])
    evidence = {"classification": row["classification"], "vehicle": None}
    sources += [registered, parent, ledger]
    if row["classification"] == "strict_arrival":
        receipt = helper.receipt(PARENT_WAVE + "-physical")
        audits = [final_cpu2 / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        tape = [final_cpu2 / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz")]
        inherited.update(binder(base, indexer, token, receipt, [*audits, *tape], release_only=tape))
        assert all(base.read(path)["passed"] for path in audits)
        assert row["stop_native"] == 2200 and row["bad_contacts"] == row["replay_error"] == 0
        assert row["physical_steps"] == base.read(audits[1])["replay_native"]
        evidence["vehicle"] = str(tape[0].parent.relative_to(ROOT))
        sources += [receipt, *audits]
    references = OUT / "REFERENCES.json"
    record.save(references, record.transport.encoded({KEY: evidence}))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources += [once, references]
    freeze(base, record, sources, "Bind the frozen staggered actor to its final reference disposition", inputs, inherited)
    (OUT / "drive").mkdir()
    unit = WAVE + "-geometry"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "150s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "run.py")], check=True)
    pid = subprocess.check_output([*CTL, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    identity = ""
    proc = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and proc.is_file():
        ticks = proc.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {ticks} {boot}\n"
    owner.write_text(identity)
    while subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "geometry.console"
    with console.open("x") as output:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=output, check=True)
    archive = helper.publish(base, "readout", OUT, [*sources, inputs, owner, console])
    result = OUT / "drive/RESULT.json"
    binder(base, indexer, token, archive, [result if result.is_file() else result.with_name("FAILURE.json")])
    data = base.read(result)
    assert data["new_physical_steps"] == data["new_formal_assignments"] == 0
    case = data["cases"][KEY]
    if case["status"] != "unexecuted":
        assert set(case["all_delays"]) == {"positive_axis_limit", "negative_axis_limit"}
        assert all([row["delay_s"] for row in cells] == list(range(97)) for cells in case["all_delays"].values())


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
