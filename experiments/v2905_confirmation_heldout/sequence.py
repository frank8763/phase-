"""Operate the frozen held-out sequence once G3 passes, without interim readouts."""

from datetime import datetime, timedelta, timezone
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from registration import ROOT, RUNS, OUT, G3, G3_FINAL, inputs, layout_blocks, save
from experiments.v2858_confirmation_g2_entry import launch as service
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

HERE = Path(__file__).resolve().parent
GATE = ROOT / "REVIEW_PENDING"
CAP = 2400
ARCHIVE_CAP = 600
LAYOUT_CAP = 42000
CACHE_CAP = 2 * 1024**3
VALID = {"strict_arrival", "safety_refusal", "bounded_nonarrival"}


def now():
    return datetime.now(timezone.utc)


def arm_scope(number):
    return RUNS / f"v2905_confirmation_heldout_arm_{number:04d}"


def state(**fields):
    stage = OUT / "STATUS.tmp"
    stage.write_bytes(inputs.encode(fields))
    stage.replace(OUT / "STATUS.json")


def verified_terminal(scope, key):
    path = scope / "ESCROW"
    receipt = inputs.read(path / "REMOTE_CLOSURE.json")
    data = (path / "TERMINAL_READBACK.json").read_bytes()
    assert inputs.digest(data) == receipt["terminal_sha256"]
    assert receipt["draft"] and receipt["verified_members"] > 0 and receipt["verified_blocks"] > 0
    assert receipt["assignment_id"] == key
    outcome = json.loads(data)
    assert outcome["assignment_id"] == key
    if outcome["classification"] in VALID:
        assert outcome["independent_audit_complete"]
        assert inputs.read(scope / "QUEUE_EXIT")["return_code"] == 0
    return outcome


def g3_running():
    with (G3 / "SUPERVISOR.lock").open("rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def wait_g3():
    end = time.monotonic() + 8 * LAYOUT_CAP
    while not G3_FINAL.is_file() or g3_running():
        if (OUT / "PAUSE").exists():
            return False
        if not g3_running() and not G3_FINAL.is_file():
            state(status="WAITING_FOR_G3_RECOVERY", completed=0)
            return False
        if time.monotonic() > end:
            raise TimeoutError("G3 handoff did not close within the eight registered layout windows")
        time.sleep(20)
    return True


def freeze(base, record):
    result = OUT / "SOURCE_READBACK.json"
    if result.exists():
        frozen = inputs.read(result)
        for name, expected in frozen["files"].items():
            assert inputs.digest((ROOT / name).read_bytes()) == expected, name
        return frozen
    source = inputs.read(G3 / "SOURCE_READBACK.json")["files"]
    files = [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md", G3_FINAL, OUT / "G3_ENTRY_GATE.json",
             OUT / "PUBLIC_INPUT_CHECK.json", OUT / "HANDOFF_CHECK.json", *sorted((OUT / "GRIDS").glob("*.json"))]
    assert len(list((OUT / "GRIDS").glob("*.json"))) == 40
    inputs.verify_design()
    for path in files:
        source[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, expected in source.items():
        assert inputs.digest((ROOT / name).read_bytes()) == expected, name
    binding = OUT / "SOURCE_BINDING.json"
    with base.locks():
        save(binding, {"files": source})
        record.sync([*files, binding], "Freeze Phase V2852 held-out orchestration after G3 verification")
        proof = record.readback([*files, binding])
        save(result, {"files": source, "git": proof})
    return inputs.read(result)


def prepare_arm(scope, key, anchor, frozen):
    scope.mkdir(exist_ok=True)
    settings = {"assignment_id": key, "prefix_anchor": str(anchor.relative_to(ROOT)) if anchor else None}
    target = scope / "ARM.json"
    if target.exists():
        assert inputs.read(target) == settings
    else:
        save(target, settings)
    paths = [target]
    layout, method = key.split("_", 1)[0], key.split("__")[1]
    if method in ("RPP", "MPPI"):
        source = OUT / f"GRIDS/{layout}.json"
        raw = source.read_bytes()
        assert inputs.digest(raw) == frozen["files"][str(source.relative_to(ROOT))]
        path = scope / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            assert path.read_bytes() == raw
        else:
            with path.open("xb") as stream:
                stream.write(raw)
        paths.append(path)
    receipt = {"files": {**frozen["files"], **{str(path.relative_to(ROOT)): inputs.digest(path.read_bytes()) for path in paths}},
               "git": frozen["git"]}
    target = scope / "SOURCE_READBACK.json"
    if target.exists():
        assert inputs.read(target) == receipt
    else:
        save(target, receipt)


def capture(base, scope, unit, key, window):
    service.UNIT, service.OUT = unit, scope
    backup = scope / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert not (OUT / "PAUSE").exists()
        assert GATE.is_file() and not backup.exists() and not (scope / "QUEUE.once").exists()
        assert service.state().get("ActiveState") in (None, "inactive")
        started = now()
        if not window.exists():
            save(window, {"started_utc": started.isoformat(),
                          "cutoff_utc": (started + timedelta(seconds=LAYOUT_CAP)).isoformat()})
        cutoff = datetime.fromisoformat(inputs.read(window)["cutoff_utc"])
        if started + timedelta(seconds=CAP + ARCHIVE_CAP) > cutoff:
            raise TimeoutError("The frozen layout window lacks one complete arm and its archive allowance")
        save(scope / "QUEUE.once", {"assignment_id": key, "unit": unit, "split": "held_out",
             "formal_assignments_claimed": 1, "wall_start_utc": started.isoformat(),
             "layout_cutoff_utc": cutoff.isoformat(), "cpu2_cap_seconds": CAP})
        GATE.rename(backup)

    final = {"assignment_id": key, "return_code": 1}
    try:
        command = base.service_environment()
        command[-1:] = [str(HERE / "check.py"), str(scope)]
        launcher = ROOT / "experiments/phase_cpu_partition/launch.sh"
        subprocess.run([str(launcher), "2", unit, f"{CAP}s", *command], check=True, timeout=20)
        end = time.monotonic() + CAP + 20
        while time.monotonic() < end:
            status = service.state()
            if int(status.get("MainPID", 0)) and not (scope / "OWNED_CHILD").exists():
                service.record_owner(status)
            if status.get("ActiveState") not in ("active", "activating", "deactivating", "reloading"):
                break
            time.sleep(1.)
        else:
            raise TimeoutError("Held-out arm wall cap elapsed")
        final["service"] = status
        terminal = scope / "drive/RESULT.json"
        if terminal.exists():
            final["return_code"] = int(inputs.read(terminal)["classification"] == "technical_censor")
    except (OSError, TimeoutError, subprocess.SubprocessError) as error:
        final["service_error"] = type(error).__name__
    finally:
        if service.state().get("ActiveState") in ("active", "activating", "deactivating", "reloading"):
            subprocess.run(["systemctl", "--user", "stop", unit], check=True, timeout=30)
        with base.locks():
            if not GATE.exists():
                GATE.write_bytes(backup.read_bytes())
            drive = scope / "drive"
            if not any((drive / name).exists() for name in ("RESULT.json", "FAILURE.json")):
                drive.mkdir(exist_ok=True)
                save(drive / "FAILURE.json", {"assignment_id": key, "classification": "technical_censor",
                    "independent_audit_complete": False, "reason": "service_ended_without_complete_terminal_record"})
            with (scope / "SERVICE.console").open("xb") as stream:
                subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                               stdout=stream, timeout=20, check=False)
            save(scope / "QUEUE_EXIT", final)


def run_layout(base, block, begin, frozen):
    layout = block["layout_id"]
    window = OUT / f"{layout}_WINDOW.json"
    anchors = {}
    seals = []
    scopes = [arm_scope(begin + index) for index in range(len(block["assignment_ids"]))]
    for key, scope in zip(block["assignment_ids"], scopes, strict=True):
        if (OUT / "PAUSE").exists():
            state(status="PAUSED_BETWEEN_ARMS", completed=begin + len(seals) - 1)
            return None
        if (scope / "QUEUE.once").exists() and not (scope / "QUEUE_EXIT").exists():
            raise RuntimeError("A claimed held-out arm requires ownership reconciliation")
        tag = f"phase-v2905-v2852-sealed-arm-{scope.name.rsplit('_', 1)[1]}"
        task = key.split("__", 1)[0]
        if not (scope / "QUEUE.once").exists():
            size = sum(path.stat().st_size for previous in scopes if previous.exists()
                       for path in previous.rglob("*") if path.is_file() and not path.is_symlink())
            assert size < CACHE_CAP
            prepare_arm(scope, key, anchors.get(task), frozen)
            state(status="HELDOUT_ACTIVE", completed=begin + len(seals) - 1)
            capture(base, scope, tag, key, window)
        esc = scope / "ESCROW/REMOTE_CLOSURE.json"
        if not esc.exists():
            cutoff = datetime.fromisoformat(inputs.read(window)["cutoff_utc"])
            allowance = min(ARCHIVE_CAP, (cutoff - now()).total_seconds())
            if allowance <= 0:
                raise TimeoutError("Held-out layout wall window expired before archive closure")
            subprocess.run([sys.executable, "-B", str(HERE / "escrow.py"), str(scope), tag],
                           check=True, timeout=allowance)
        outcome = verified_terminal(scope, key)
        if outcome["classification"] in VALID:
            anchors.setdefault(task, scope / "drive/vehicle")
        elif outcome["classification"] == "unexecuted":
            assert outcome["vehicle_steps"] == 0 and outcome["reason"] == "common_start_refused"
        else:
            raise RuntimeError(f"Held-out technical or evidence stop at ordinal {scope.name.rsplit('_', 1)[1]}")
        seals.append({"assignment_id": key, "scope": str(scope.relative_to(ROOT)),
                      "receipt_sha256": inputs.digest(esc.read_bytes())})
    return {"layout_id": layout, "sealed_arms": seals}


def execute():
    if (OUT / "FINAL/RESULT.json").exists():
        return
    state(status="WAITING_FOR_G3_VERIFICATION", completed=0)
    if not wait_g3():
        return
    if not (OUT / "G3_ENTRY_GATE.json").exists():
        subprocess.run(["/usr/bin/taskset", "-c", "6", sys.executable, "-B", str(HERE / "gate.py")],
                       check=True, timeout=180)
    grade = inputs.read(OUT / "G3_ENTRY_GATE.json")
    assert grade["status"] == "G3_VERIFIED_READY_FOR_REGISTERED_HELDOUT"
    assert grade["frozen_snapshot_sha256"] == inputs.digest(G3_FINAL.read_bytes())
    base, record = transport()
    frozen = freeze(base, record)
    closures = []
    for index, block in enumerate(layout_blocks("held_out")):
        layout = block["layout_id"]
        checkpoint = OUT / f"{layout}_CLOSURE.json"
        if checkpoint.exists():
            closure = inputs.read(checkpoint)
            assert [row["assignment_id"] for row in closure["sealed_arms"]] == block["assignment_ids"]
        else:
            closure = run_layout(base, block, index * 14 + 1, frozen)
            if closure is None:
                return
            save(checkpoint, closure)
        closures.append({"layout_id": layout, "sha256": inputs.digest(checkpoint.read_bytes())})
    ready = OUT / "ALL_LAYOUTS_CLOSED.json"
    if not ready.exists():
        save(ready, {"layouts": closures, "registrations_closed": 560})
    state(status="ALL_LAYOUTS_CLOSED_ANALYSIS_PENDING", completed=560)
    subprocess.run(["/usr/bin/taskset", "-c", "6", sys.executable, "-B", str(HERE / "report.py")],
                   check=True, timeout=600)
    state(status="FINAL_RESULT_READY", completed=560)


def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    with (OUT / "SUPERVISOR.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            execute()
        except Exception as error:
            with (OUT / "STOP.console").open("a") as stream:
                stream.write(f"{now().isoformat()} {type(error).__name__}: {error}\n")
            stage = OUT / "STATUS.json"
            prior = inputs.read(stage) if stage.exists() else {}
            state(status="BLOCKED", completed=prior.get("completed", 0), reason=type(error).__name__)
            raise


if __name__ == "__main__":
    main()
