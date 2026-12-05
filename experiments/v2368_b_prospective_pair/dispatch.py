"""Execute and publish the bounded prospective B pair on the Phase partition."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2368_b_prospective_pair"
PARENT = ROOT / "runs/v2332_dynamic_alternate_phase"
KEY = "visible_crossing_B"
ARMS = ("SHORT", "LONG")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def receipt(tag):
    return ROOT / "runs" / f"phase-{tag}-20261206-transport/REMOTE_CLOSURE.json"


def anchors(base):
    record = base.record
    reference = PARENT / KEY / "REFERENCE/drive"
    short = PARENT / KEY / "RP-CCR-AXIS/drive"
    long = ROOT / "runs/v2348_causal_parked_crossing_branch" / KEY / "CAUSAL-LONG-REFUGE/drive"
    trace = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json")
    input_groups = {
        "v2332-visible-b-alt-reference": [reference / "vehicle" / name for name in trace[:4]],
        "v2332-visible-b-alt-rp-ccr-axis": [short / "vehicle" / name for name in trace] + [short / "CAUSAL_DECISIONS.jsonl"],
        "v2348-causal-parked-crossing-branch": [long / "vehicle" / name for name in trace],
        "v2352-online-entry-trace-validation": [],
        "v2357-crossing-a-pair-long": [],
    }
    sources = [ROOT / "experiments" / path for path in (
        "v2357_crossing_a_paired_commitment/run.py", "v2357_crossing_a_paired_commitment/audit.py",
        "v2351_online_causal_refuge/run.py", "v2352_online_entry_trace_validation/screen.py",
        "v2346_crossing_certified_refuge_branch/run.py",
    )]
    evidence = [receipt(tag) for tag in input_groups]
    git_inputs = set(sources + [PARENT / "TASKS.json"])
    actual = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for tag, local_files in input_groups.items():
        proof = base.read(receipt(tag))
        assert proof["verified_blocks"] > 0 and proof["verified_members"] > 0
        for name, digest in proof["git_readback"]["files"].items():
            path = ROOT / name
            if path in git_inputs:
                assert record.transport.sha(path.read_bytes()) == digest, name
                git_inputs.remove(path)
        if local_files:
            release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
            index, = [asset for asset in release["assets"] if asset["name"] == "ROUND.INDEX.json"]
            raw = record.get_bytes(index, token)
            assert record.transport.sha(raw) == proof["index_sha256"]
            contents = json.loads(raw)
            assert contents["sha256"] == proof["archive_sha256"]
            members = {row["name"]: row for row in contents["members"]}
            for path in local_files:
                name = str(path.relative_to(ROOT))
                member = members[name]
                assert path.stat().st_size == member["bytes"]
                assert record.transport.sha(path.read_bytes()) == member["sha256"], name
                actual[name] = member["sha256"]
    assert not git_inputs, git_inputs
    assert base.read(reference / "RESULT.json")["development_pose_arrival"]
    verified = OUT / "ANCHORS.json"
    record.save(verified, record.transport.encoded(actual))
    return [*sources, *evidence, verified]


def invoke(base, stage, seconds):
    unit = f"phase-v2368-b-{stage.lower()}"
    command = [*base.service_environment()[:-1], str(HERE / "run.py"), stage]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", unit, f"{seconds}s", *command], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl + ["show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        with (OUT / "OWNED_CHILD").open("a") as stream:
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run(ctl + ["is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / f"{stage}.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def publish(base, name, scope, extra):
    record = base.record
    selected = [scope / "drive" / file for file in (*base.NAMES, "TRAJECTORY_AUDIT.json", "LONG_CERTIFICATE.json", "LONG_ATTEMPTS.jsonl")
                if (scope / "drive" / file).is_file()]

    def api(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Prospective B matched commitment experiment. Formal trial denominators are unchanged."
        return base.transport_api(route, value=value)

    with base.locks():
        record.transport.api = api
        try:
            record.sync([*selected, *extra], f"Record prospective B paired evidence {name}")
            record.archive(scope, f"phase-v2368-b-pair-{name.lower()}-20261206", extra=[*selected, *extra])
        finally:
            record.transport.api = base.transport_api


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 2400
    os.chdir(ROOT)
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    old = load(ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    assert not (OUT / "QUEUE.once").exists()
    source = anchors(base)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    task = OUT / "CANDIDATE_TASKS.json"
    record.save(task, (PARENT / "TASKS.json").read_bytes())
    source += [task] + [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "compare.py", "dispatch.py")]
    proof = OUT / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {arm: "unexecuted" for arm in ARMS}
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        record.sync(source, "Freeze the prospective B short and long ablation")
        record.save(proof, record.transport.encoded(record.readback(source)))
        gate.rename(saved)
    try:
        console = invoke(base, "preflight", 180)
        qualification = [OUT / name for name in ("PREFLIGHT.json", "AUDITOR_REHEARSAL.json")]
        extra = [*source, proof, console, *(path for path in qualification if path.is_file())]
        if not all(path.is_file() and base.read(path)["passed"] for path in qualification):
            scope = OUT / "ENTRY"
            (scope / "drive").mkdir(parents=True)
            record.save(scope / "drive/RESULT.json", record.transport.encoded({"qualification_passed": False, "arms": states}))
            publish(base, "ENTRY", scope, extra)
            return
        pair_proof = OUT / "PAIR_READBACK.json"
        with base.locks():
            record.sync(qualification, "Verify the common B initial certificate and both archived audit fixtures")
            record.save(pair_proof, record.transport.encoded(record.readback([*source, *qualification])))
        results = []
        for arm in ARMS:
            if time.monotonic() + 900 > deadline:
                break
            states[arm] = "technical_censor"
            console = invoke(base, arm, 720)
            scope = OUT / KEY / arm
            drive = scope / "drive"
            drive.mkdir(parents=True, exist_ok=True)
            if not any((drive / name).is_file() for name in base.NAMES[:2]):
                record.save(drive / "FAILURE.json", record.transport.encoded({"stage": "NO_TERMINAL_RECORD"}))
            publish(base, arm, scope, [*extra, pair_proof, console])
            states[arm] = old.classify(base, scope)
            results.extend([receipt(f"v2368-b-pair-{arm.lower()}"), *(drive / name for name in base.NAMES[:2] if (drive / name).is_file())])
            if states[arm] == "technical_censor":
                break
        if all(state not in {"unexecuted", "technical_censor"} for state in states.values()):
            scope = OUT / "PAIR"
            (scope / "drive").mkdir(parents=True)
            console = invoke(base, "compare", 90)
            terminal = scope / "drive/RESULT.json"
            if not terminal.is_file():
                record.save(scope / "drive/FAILURE.json", record.transport.encoded({"stage": "PAIR_AUDIT", "arms": states}))
            publish(base, "PAIR", scope, [*results, console])
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
