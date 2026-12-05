"""Archive the registered screen and execute both shifted B comparisons serially."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2371_b_shifted_phase_pairs"
SCREEN = ROOT / "runs/v2370_b_phase_reference_geometry"
KEY = "visible_crossing_B"
WAVE = "phase-v2371-b-shifted-phases"
CONDITIONS = ("minus4", "plus4")
ARMS = ("SHORT", "LONG")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def receipt(tag):
    return ROOT / "runs" / f"{tag}-20261206-transport/REMOTE_CLOSURE.json"


def wait_parent():
    completion = ROOT / "runs/v2368_b_prospective_pair/QUEUE_EXIT"
    for _ in range(180):
        if completion.is_file():
            return int(completion.read_text())
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2368-b-pair.service"])
        if running.returncode:
            break
        time.sleep(10)
    raise RuntimeError("V2368 did not produce an owned terminal state")


def invoke(base, condition, stage, seconds):
    unit = f"{WAVE}-{condition}-{stage.lower()}"
    command = [*base.service_environment()[:-1], str(HERE / "run.py"), condition, stage]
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
    console = OUT / f"{condition}-{stage}.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    return console


def publish(base, label, scope, source):
    record = base.record
    drive = scope / "drive"
    drive.mkdir(parents=True, exist_ok=True)
    if not any((drive / name).is_file() for name in base.NAMES[:2]):
        record.save(drive / "FAILURE.json", record.transport.encoded({"stage": label, "terminal_record_present": False}))
    evidence = [drive / name for name in (*base.NAMES, "ACTOR_AUDIT.json", "TRAJECTORY_AUDIT.json", "LONG_CERTIFICATE.json",
                "LONG_ATTEMPTS.jsonl") if (drive / name).is_file()]
    tag = f"{WAVE}-{label.lower()}"

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Phase two registered shifted actor phases. Development and formal results are counted separately."
        return base.transport_api(route, value=value)

    with base.locks():
        record.transport.api = scoped
        try:
            record.sync([*evidence, *source], f"Record the registered shifted B evidence for {label}")
            record.archive(scope, f"{tag}-20261206", extra=[*evidence, *source])
        finally:
            record.transport.api = base.transport_api
    return receipt(tag)


def qualify_reference(base, drive):
    if not (drive / "RESULT.json").is_file():
        return "technical_censor"
    if not all(base.read(drive / f"{audit}.json")["passed"] for audit in ("REPLAY", "INDEPENDENT_AUDIT", "ACTOR_AUDIT")):
        return "technical_censor"
    return "arrival" if base.read(drive / "RESULT.json")["development_pose_arrival"] else "other_nonarrival"


def run_condition(base, condition, definition, state, source, deadline):
    record = base.record
    case = OUT / condition
    case.mkdir(exist_ok=False)
    inputs = record.transport.encoded({"tasks": {KEY: definition}})
    tasks = [case / name for name in ("TASKS.json", "CANDIDATE_TASKS.json")]
    for path in tasks:
        record.save(path, inputs)
    proof = case / "SOURCE_READBACK.json"
    source = [*source, *tasks]
    with base.locks():
        record.sync(source, f"Freeze the registered {condition} B reference and matched arms")
        record.save(proof, record.transport.encoded(record.readback(source)))
    if time.monotonic()+900 > deadline:
        return False
    reference = case / KEY / "REFERENCE"
    state["reference"] = "technical_censor"
    console = invoke(base, condition, "reference", 720)
    first_receipt = publish(base, f"{condition}-reference", reference, [*source, proof, console])
    state["reference"] = qualify_reference(base, reference / "drive")
    if state["reference"] != "arrival":
        return False
    console = invoke(base, condition, "preflight", 90)
    preflight = case / "PREFLIGHT.json"
    meta = [*source, proof, first_receipt, console]
    if not preflight.is_file() or not base.read(preflight)["passed"]:
        publish(base, f"{condition}-preflight", case / "ENTRY", [*meta, *([preflight] if preflight.is_file() else [])])
        return False
    gate = case / "PAIR_READBACK.json"
    with base.locks():
        record.sync([first_receipt, preflight], f"Bind the measured {condition} B first frame and parking certificate")
        record.save(gate, record.transport.encoded(record.readback([*source, first_receipt, preflight])))
    meta += [preflight, gate]
    close = []
    classify = load(ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py").classify
    for arm in ARMS:
        if time.monotonic()+900 > deadline:
            return False
        state[arm] = "technical_censor"
        console = invoke(base, condition, arm, 720)
        scope = case / KEY / arm
        remote = publish(base, f"{condition}-{arm}", scope, [*meta, console])
        state[arm] = classify(base, scope)
        if state[arm] == "technical_censor":
            return False
        close.extend([remote, scope / "drive/RESULT.json"])
    scope = case / "PAIR"
    (scope / "drive").mkdir(parents=True)
    console = invoke(base, condition, "compare", 90)
    publish(base, f"{condition}-pair", scope, [*close, console])
    state["pair_verified"] = (scope / "drive/RESULT.json").is_file()
    return state["pair_verified"]


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic()+5400
    os.chdir(ROOT)
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    exit_code = wait_parent()
    screen = SCREEN / "drive/RESULT.json"
    assert (SCREEN / "QUEUE_EXIT").read_text().strip() == "0"
    failed = ROOT / "runs/v2369_b_phase_screen"
    proof = publish(base, "geometry", SCREEN, [screen, SCREEN / "IDEAL/drive/RESULT.json", SCREEN / "QUEUE_EXIT",
        SCREEN / "QUEUE.once", SCREEN / "OWNED_CHILD", failed / "LAUNCH_FAILURE.console", failed / "QUEUE.once",
        failed / "QUEUE_EXIT", ROOT / "experiments/v2369_b_phase_screen/PROTOCOL.md",
        ROOT / "experiments/v2369_b_phase_screen/screen.py", ROOT / "experiments/v2370_b_phase_reference_geometry/PROTOCOL.md",
        ROOT / "experiments/v2370_b_phase_reference_geometry/screen.py"])
    previous = receipt("phase-v2368-b-pair-pair")
    pair = ROOT / "runs/v2368_b_prospective_pair/PAIR/drive/RESULT.json"
    assert exit_code == 0 and previous.is_file() and pair.is_file() and base.read(pair)["passed"]
    assert base.read(previous)["verified_members"] > 0
    definitions = base.read(screen)["registered_conditions"]
    assert [row["phase_shift_s"] for row in definitions] == [-4, 4]
    assert all(row["reference_task"]["seed"] == 10060101 for row in definitions)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")] + [proof, previous, screen, pair]
    source += [ROOT / "experiments" / name for name in (
        "v2368_b_prospective_pair/compare.py", "v2368_b_prospective_pair/audit.py",
        "v2357_crossing_a_paired_commitment/run.py", "v2357_crossing_a_paired_commitment/audit.py",
        "v2299_visible_crossing_reference/run.py", "v2299_visible_crossing_reference/audit.py",
        "v2299_visible_crossing_reference/scene.py")]
    states = {condition: {"reference": "unexecuted", "SHORT": "unexecuted", "LONG": "unexecuted", "pair_verified": False}
              for condition in CONDITIONS}
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for condition, row in zip(CONDITIONS, definitions, strict=True):
            if row["eligible_for_physical_reference"] and not run_condition(base, condition, row["reference_task"], states[condition], source, deadline):
                break
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"conditions": states, "new_formal_tasks": 0}))
    publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *source])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
