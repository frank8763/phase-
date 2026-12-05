"""Freeze a recovery view and run the sole unused counterpart after the audit."""
from datetime import datetime, timedelta
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2335_dynamic_axis_audit_recovery"
PARENT = ROOT / "runs/v2331_dynamic_axis_ablation"
STATIC = ROOT / "runs/v2330_static_terminal_alignment"
SCOPE = OUT / "visible_crossing_B/RP-CCR-AXIS"
spec = importlib.util.spec_from_file_location(
    "phase_v2335_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
record = base.record
TAG = "phase-v2335-visible-b-rp-ccr-axis-20261206"


def read(path):
    return json.loads(path.read_text())


def run_isolated(name, file, tail=(), seconds=720):
    env = [*base.service_environment()[:-1], str(HERE / file), *tail]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", name,
                    f"{seconds}s", *env], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.run(ctl+["show", name, "-p", "MainPID", "--value"],
                         capture_output=True, text=True).stdout.strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{name} {pid} {start} {boot}\n")
    while subprocess.run(ctl+["is-active", "--quiet", name]).returncode == 0:
        time.sleep(2)
    with (OUT / (name+".console")).open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", name, "--no-pager", "-o", "cat"], stdout=stream, check=True)


def freeze():
    old = read(PARENT / "SOURCE_READBACK.json")
    for path, digest in old["files"].items():
        assert record.transport.sha((ROOT / path).read_bytes()) == digest, path
    own = [HERE / name for name in ("PROTOCOL.md", "audit.py", "dispatch_recovery.py", "run_counterpart.py")]
    own += [OUT / name for name in ("PREFLIGHT.json", "AXIS-ABLATION_CAUSAL_AUDIT.json",
                                   "AXIS-ABLATION_RECOVERED_OUTCOME.json")]
    report_paths = [ROOT/name for name in ("docs/V2330_STATIC_TERMINAL_ALIGNMENT_20261206.md",
                                          "docs/figures/v2330_terminal_alignment_two_directions.png",
                                          "experiments/v2330_static_terminal_alignment/report_static.py",
                                          "experiments/v2330_static_terminal_alignment/static_envelope_readout.py")]
    report_paths += [STATIC / name for name in ("STATIC_REPORT_SUMMARY.json", "STATIC_ENVELOPE_READOUT.json")]
    with base.locks():
        record.sync(own + report_paths, "Restore dynamic causal audit and freeze the unused counterpart")
        verified = record.readback(own + report_paths)
        record.save(STATIC / "REPORT_REMOTE_READBACK.json", record.transport.encoded({
            "commit": verified["commit"],
            "files": {str(path.relative_to(ROOT)): verified["files"][str(path.relative_to(ROOT))] for path in report_paths}}))
        verified["inherited_actual_git"] = old["commit"]
        verified["files"] = {**old["files"], **{str(path.relative_to(ROOT)):
            verified["files"][str(path.relative_to(ROOT))] for path in own}}
        record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(verified))


def close():
    drive = SCOPE / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in base.NAMES[:2]):
        record.save(drive / "FAILURE.json", record.transport.encoded({
            "stage": "SERVICE_EXIT_WITHOUT_TERMINAL_RECORD", "formal_task": False,
        }))
    journal = OUT / "phase-v2335-rpccr-axis-drive.console"
    (SCOPE / "SERVICE.console").write_bytes(journal.read_bytes())
    evidence = [drive / name for name in (*base.NAMES, "TRAJECTORY_AUDIT.json") if (drive / name).is_file()]
    extras = [HERE / "PROTOCOL.md", OUT / "SOURCE_READBACK.json", OUT / "AXIS-ABLATION_CAUSAL_AUDIT.json",
              OUT / "AXIS-ABLATION_RECOVERED_OUTCOME.json"]
    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Matched fixed-axis memory, after recorded-data-only audit recovery of the ablation."
        return base.transport_api(route, value=value)
    with base.locks():
        record.sync(evidence + extras, "Record the formerly-unused dynamic fixed-axis counterpart")
        record.transport.api = scoped
        try:
            record.archive(SCOPE, TAG, extra=evidence+extras)
        finally:
            record.transport.api = base.transport_api
    assert (drive / "RESULT.json").is_file()
    assert read(drive/"TRAJECTORY_AUDIT.json")["passed"] and read(drive/"REPLAY.json")["passed"]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior_release = ROOT / "runs/phase-v2331-visible-b-axis-ablation-20261206-transport/REMOTE_CLOSURE.json"
    assert read(prior_release)["verified_members"] > 0 and (PARENT / "QUEUE_EXIT").read_text().strip() == "1"
    assert not (PARENT / "visible_crossing_B/RP-CCR-AXIS").exists()
    gate = ROOT / "REVIEW_PENDING"
    assert gate.read_text().startswith("V2331 dynamic mechanism queue closed")
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now().astimezone().isoformat()+"\n")
    with base.locks():
        gate.rename(OUT / "PRIOR_REVIEW_GATE")
    try:
        deadline = datetime.now().astimezone() + timedelta(minutes=40)
        record.transport.api = base.transport_api
        run_isolated("phase-v2335-archived-axis-audit", "audit.py", ("--recover",), 540)
        assert read(OUT / "AXIS-ABLATION_RECOVERED_OUTCOME.json")["passed"]
        freeze()
        assert datetime.now().astimezone() + timedelta(minutes=15) < deadline
        run_isolated("phase-v2335-rpccr-axis-drive", "run_counterpart.py")
        close()
    finally:
        with gate.open("x") as stream:
            stream.write("V2335 dynamic axis recovery queue closed; overnight follow-up continues.\n")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
