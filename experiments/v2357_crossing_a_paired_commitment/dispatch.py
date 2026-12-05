"""Own the matched A experiment through independent remote closure."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2357_crossing_a_paired_commitment"
REFERENCE = ROOT / "runs/v2356_crossing_a_visible_reference"
ARMS = ("SHORT", "LONG")


def invoke(base, stage, wall):
    unit = f"phase-v2357-crossing-a-{stage.lower()}"
    env = [*base.service_environment()[:-1], str(HERE / "run.py"), stage]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{wall}s", *env], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl+["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as file:
            file.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run(ctl+["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / f"{stage}.console"
    with console.open("x") as file:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=file, check=True)
    return console


def publish(base, scope, name, extra):
    record = base.record
    evidence = [scope / "drive" / file for file in (*base.NAMES, "TRAJECTORY_AUDIT.json", "LONG_CERTIFICATE.json", "LONG_ATTEMPTS.jsonl")
                if (scope / "drive" / file).is_file()]
    tag = f"phase-v2357-crossing-a-pair-{name.lower()}-20261206"

    def api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Matched A route experiment with the unchanged safety gate and complete braking."
        return base.transport_api(route, value=value)

    with base.locks():
        record.transport.api = api
        record.sync([*evidence, *extra], f"Record the A crossing commitment experiment {name}")
        record.archive(scope, tag, extra=evidence+extra)
        record.transport.api = base.transport_api


def classify(base, scope):
    folder = scope / "drive"
    final = folder / "RESULT.json"
    if not final.is_file():
        return "technical_censor"
    assert base.read(folder / "REPLAY.json")["passed"] and base.read(folder / "TRAJECTORY_AUDIT.json")["passed"]
    value = base.read(final)
    if value["development_pose_arrival"]:
        return "arrival"
    return "safety_refusal" if value["termination"] == "RESERVED_STOP_EXHAUSTED" else "other_nonarrival"


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic()+2400
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2357_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    parent_proof = ROOT / "runs/phase-v2356-crossing-a-visible-reference-20261206-transport/REMOTE_CLOSURE.json"
    entry_proof = ROOT / "runs/phase-v2352-online-entry-trace-validation-20261206-transport/REMOTE_CLOSURE.json"
    entry_inputs = {"experiments/v2352_online_entry_trace_validation/screen.py",
                    "experiments/v2352_online_entry_trace_validation/PROTOCOL.md",
                    "runs/v2352_online_entry_trace_validation/drive/RESULT.json"}
    for path in (parent_proof, entry_proof):
        receipt = base.read(path)
        assert receipt["verified_members"] > 0
        bound = receipt["git_readback"]["files"]
        dependencies = set(bound) if path == parent_proof else entry_inputs
        assert dependencies <= set(bound)
        for item, expected in ((item, bound[item]) for item in dependencies):
            assert record.transport.sha((ROOT / item).read_bytes()) == expected, item
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    tasks = OUT / "CANDIDATE_TASKS.json"
    task = base.read(REFERENCE / "TASKS.json")["tasks"]["visible_crossing_A"]
    # The shared legacy entry uses this lookup key. The physical task ID,
    # source and full task body are that of the A reference.
    record.save(tasks, record.transport.encoded({"tasks": {"visible_crossing_B": task}}))
    source = [HERE / file for file in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")] + [tasks, parent_proof, entry_proof]
    source += [ROOT / item for item in ("experiments/v2351_online_causal_refuge/run.py",
        "experiments/v2352_online_entry_trace_validation/screen.py", "experiments/v2346_crossing_certified_refuge_branch/run.py")]
    source += sorted(OUT.glob("SOURCE_PREFLIGHT_*"))
    source_receipt = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    status = {arm: "unexecuted" for arm in ARMS}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the matched online short and long commitment on the visible A course")
        record.save(source_receipt, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        console = invoke(base, "preflight", 90)
        proof = OUT / "PREFLIGHT.json"
        extras = [*source, source_receipt, console]
        if proof.is_file():
            extras.append(proof)
        if not proof.is_file() or not base.read(proof)["passed"]:
            scope = OUT / "FIRST_FRAME"
            (scope / "drive").mkdir(parents=True, exist_ok=False)
            record.save(scope / "drive/RESULT.json", record.transport.encoded({"both_unexecuted": True,
                "preflight_report_present": proof.is_file(), "new_physical_steps": 0}))
            publish(base, scope, "entry", extras)
            return
        pair = OUT / "PAIR_READBACK.json"
        with base.locks():
            record.sync([proof], "Bind the actual common A first packet and actionable initial certificate")
            record.save(pair, record.transport.encoded(record.readback([proof, *source])))
        for arm in ARMS:
            if time.monotonic()+840 >= deadline:
                break
            console = invoke(base, arm, 720)
            scope = OUT / "visible_crossing_A" / arm
            folder = scope / "drive"
            folder.mkdir(parents=True, exist_ok=True)
            if not any((folder / item).exists() for item in ("RESULT.json", "FAILURE.json")):
                record.save(folder / "FAILURE.json", record.transport.encoded({"stage": "NO_TERMINAL_RECORD"}))
            publish(base, scope, arm, [*extras, pair, console])
            status[arm] = classify(base, scope)
            if status[arm] == "technical_censor":
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(status))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
