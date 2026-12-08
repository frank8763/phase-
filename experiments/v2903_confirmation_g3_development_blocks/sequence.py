"""Continue the registered development layouts with bounded, audited claims."""

from datetime import datetime, timedelta, timezone
import fcntl
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2858_confirmation_g2_entry import launch as service
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport
from experiments.v2890_confirmation_g3_d101_static_continuation import sequence as existing
from experiments.v2898_confirmation_g3_development_ledger import ledger

RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
GATE = ROOT / "REVIEW_PENDING"
D101 = RUNS / "v2899_confirmation_g3_d101_dynamic_a_continuation/CHECKPOINT.json"
SOURCE = RUNS / "v2902_confirmation_g3_d101_dynamic_a_mppi/SOURCE_READBACK.json"
MAX_ARM = 2400
MAX_ARCHIVE = 600
MAX_LAYOUT = 42000
MAX_ACTIVE_BYTES = 2 * 1024**3


def time_utc():
    return datetime.now(timezone.utc)


def save(path, record):
    with path.open("xb") as stream:
        stream.write(inputs.encode(record))


def scope_for(key):
    name = re.sub(r"[^a-zA-Z0-9]+", "_", key).strip("_").lower()
    scope = RUNS / f"v2903_confirmation_g3_{name}"
    tag = f"phase-{scope.name.replace('_', '-')}-20261208"
    return scope, tag


def source_files():
    files = [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md", D101]
    files += sorted((ROOT / "experiments/v2898_confirmation_g3_development_ledger").glob("*.py"))
    files += sorted((OUT / "GRIDS").glob("*.json"))
    assert len([path for path in files if path.parent == OUT / "GRIDS"]) == 8
    return files


def freeze(base, record):
    frozen = OUT / "SOURCE_READBACK.json"
    if frozen.exists():
        return inputs.read(frozen)
    files = source_files()
    source = inputs.read(SOURCE)["files"]
    for file in files:
        source[str(file.relative_to(ROOT))] = inputs.digest(file.read_bytes())
    for name, sha in source.items():
        assert inputs.digest((ROOT / name).read_bytes()) == sha, name
    binding = OUT / "SOURCE_BINDING.json"
    save(binding, {"files": source})
    with base.locks():
        record.sync([*files, binding], "Freeze the remaining Phase G3 development block driver")
        proof = record.readback([*files, binding])
        save(frozen, {"files": source, "git": proof})
    return inputs.read(frozen)


def layout_cutoff(layout_id):
    if layout_id == "D101":
        return datetime.fromisoformat(inputs.read(D101)["layout_cutoff_utc"])
    path = OUT / f"{layout_id}_WINDOW.json"
    if not path.exists():
        start = time_utc()
        save(path, {"layout_id": layout_id, "started_utc": start.isoformat(),
                    "cutoff_utc": (start + timedelta(seconds=MAX_LAYOUT)).isoformat()})
    return datetime.fromisoformat(inputs.read(path)["cutoff_utc"])


def bind_arm(base, record, key, scope, anchor, frozen):
    scope.mkdir(exist_ok=True)
    assert not (scope / "QUEUE.once").exists()
    settings = scope / "ARM.json"
    save(settings, {"assignment_id": key, "prefix_anchor": str(anchor.relative_to(ROOT)) if anchor else None})
    files = [settings]
    layout, method = key.split("_", 1)[0], key.split("__")[1]
    if method in ("RPP", "MPPI"):
        out = scope / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        record.save(out, (OUT / f"GRIDS/{layout}.json").read_bytes())
        files.append(out)
    source = {**frozen["files"], **{str(file.relative_to(ROOT)): inputs.digest(file.read_bytes()) for file in files}}
    with base.locks():
        record.sync(files, "Bind Phase development assignment " + key)
        proof = record.readback(files)
        save(scope / "SOURCE_READBACK.json", {"files": source, "git": proof})


def run_capture(base, scope, unit, key, cutoff):
    service.UNIT, service.OUT = unit, scope
    backup = scope / "PRIOR_REVIEW_GATE"
    with base.locks():
        now = time_utc()
        assert now + timedelta(seconds=MAX_ARM + MAX_ARCHIVE) <= cutoff
        assert GATE.is_file() and not backup.exists() and not (scope / "QUEUE.once").exists()
        assert service.state().get("ActiveState") in (None, "inactive")
        save(scope / "QUEUE.once", {"assignment_id": key, "unit": unit, "split": "development",
            "formal_assignments_claimed": 1, "wall_start_utc": now.isoformat(),
            "layout_cutoff_utc": cutoff.isoformat(), "cpu2_cap_seconds": MAX_ARM})
        GATE.rename(backup)
    final = {"assignment_id": key, "return_code": 1}
    try:
        command = base.service_environment()
        command[-1:] = [str(HERE / "check.py"), str(scope)]
        launch = ROOT / "experiments/phase_cpu_partition/launch.sh"
        subprocess.run([str(launch), "2", unit, f"{MAX_ARM}s", *command], check=True, timeout=20)
        end = time.monotonic() + MAX_ARM + 20
        while time.monotonic() < end:
            state = service.state()
            if int(state.get("MainPID", 0)) and not (scope / "OWNED_CHILD").exists():
                service.record_owner(state)
            if state.get("ActiveState") not in ("active", "activating", "deactivating", "reloading"):
                break
            time.sleep(1.)
        else:
            raise TimeoutError("Development service exceeded the frozen arm wall cap")
        final["service"] = state
        result = scope / "drive/RESULT.json"
        if result.exists():
            final["classification"] = inputs.read(result)["classification"]
            final["return_code"] = int(final["classification"] == "technical_censor")
    finally:
        if service.state().get("ActiveState") in ("active", "activating", "deactivating", "reloading"):
            subprocess.run(["systemctl", "--user", "stop", unit], check=True, timeout=30)
        with base.locks():
            if not GATE.exists():
                GATE.write_bytes(backup.read_bytes())
            with (scope / "SERVICE.console").open("xb") as stream:
                subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                               stdout=stream, timeout=20, check=False)
            service.write(scope / "QUEUE_EXIT", final)
        if not any((scope / "drive" / name).is_file() for name in ("RESULT.json", "FAILURE.json")):
            drive = scope / "drive"
            drive.mkdir(exist_ok=True)
            save(drive / "FAILURE.json", {"assignment_id": key, "classification": "technical_censor",
                "independent_audit_complete": False, "reason": "service_ended_without_complete_terminal_record"})


def archive(key, scope, tag, cutoff):
    seconds = min(MAX_ARCHIVE, (cutoff - time_utc()).total_seconds())
    if seconds <= 0:
        raise TimeoutError("Layout cutoff elapsed before source and evidence readback")
    subprocess.run([sys.executable, "-B", str(HERE / "archive_arm.py"), key, str(scope), tag],
                   check=True, timeout=seconds)


def check_active_bytes(batches, layout_id):
    files = [scope_for(key)[0] for key in batches]
    total = sum(item.stat().st_size for scope in files if scope.exists()
                for item in scope.rglob("*") if item.is_file() and not item.is_symlink())
    if total >= MAX_ACTIVE_BYTES:
        raise RuntimeError(f"{layout_id} active cache reached its 2 GiB cap")
    return total


def run(base, record, frozen):
    assert inputs.read(D101)["status"] == "D101_DYNAMIC_A_CLOSED"
    source = inputs.read(RUNS / "v2886_confirmation_g3_development_plan/CHECK.json")
    batches = source["development_batches_in_registered_order"]
    old_censor = "D101_static__RPP"
    for batch in batches:
        layout = batch["layout_id"]
        items = batch["assignment_ids"]
        for key in items:
            known = {row["assignment_id"]: row for row in ledger.build()["rows"]}
            current = known[key]
            if current["execution"] == "closed":
                if current["classification"] == "technical_censor" and key != old_censor:
                    raise RuntimeError(f"Original technical censor prevents further claims: {key}")
                continue
            if current["execution"] == "active":
                raise RuntimeError(f"Claim already owned or missing terminal receipt: {key}")
            index = items.index(key)
            task = key.split("__", 1)[0]
            siblings = [known[k] for k in items[:index] if k.startswith(task + "__")]
            paired = next((row for row in siblings if row["independent_audit_complete"]), None)
            anchor = (ROOT / paired["result_path"]).parent / "vehicle" if paired else None
            scope, tag = scope_for(key)
            cutoff = layout_cutoff(layout)
            check_active_bytes(items, layout)
            if current["execution"] == "unclaimed":
                if not (scope / "SOURCE_READBACK.json").exists():
                    bind_arm(base, record, key, scope, anchor, frozen)
                run_capture(base, scope, tag.removesuffix("-20261208"), key, cutoff)
            archive(key, scope, tag, cutoff)
            result = existing.closed(scope, tag)
            print(inputs.encode({"assignment_id": key, "classification": result["classification"],
                  "goal_distance_m": result.get("goal_distance_m"), "vehicle_steps": result["vehicle_steps"]}).decode(),
                  end="", flush=True)
        snapshot = ledger.build()
        output = OUT / f"{layout}_CHECKPOINT.json"
        if not output.exists():
            save(output, snapshot)
    save(OUT / "FINAL_G3_CHECKPOINT.json", ledger.build())


def main():
    assert os.sched_getaffinity(0) == {5}
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    with (OUT / "SUPERVISOR.lock").open("ab") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        base, record = transport()
        run(base, record, freeze(base, record))


if __name__ == "__main__":
    main()
