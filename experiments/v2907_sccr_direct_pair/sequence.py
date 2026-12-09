"""Run the eight public V2907 qualification arms with the Phase supervisor."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport
from experiments.v2907_sccr_direct_pair.actor_binding import hash_file
from experiments.v2907_sccr_direct_pair.capture import ACTIVE_CACHE_BYTES, ARM_SECONDS, HELDOUT, HERE, MESA, PAIR, RUNS, save
from experiments.v2907_sccr_direct_pair.metrics import METHODS, VALID_OUTCOMES
from experiments.v2907_sccr_direct_pair.registered_inputs import QUALIFICATION_TASKS, RegisteredInputs
from experiments.v2907_sccr_direct_pair.source_bindings import collect, inputs


REVIEW = ROOT / "REVIEW_PENDING"
ARCHIVE_SECONDS = 600
BLOCK_SECONDS = 18000
TOTAL_SECONDS = 312000
MATERIALS = ("RESULT.json", "CAUSAL_AUDIT.json", "PAIR_AUDIT.json", "REPLAY.json", "TIMING.json")


def now():
    return datetime.now(timezone.utc)


def bind_final():
    cached = HELDOUT / "STATUS.json"
    final = HELDOUT / "FINAL/RESULT.json"
    if not final.is_file() or inputs.read(cached)["status"] != "FINAL_RESULT_READY":
        raise ValueError("V2907 waits for the final V2905 result")
    check = inputs.read(final)
    if (check["status"] != "FINAL_REGISTERED_ANALYSIS_COMPLETE" or check["closed_layouts"] != 40
            or check["heldout_registrations"] != 560 or check["development_registrations"] != 112):
        raise ValueError("The held-out closure differs from the original registration")
    for name, digest in (("ALL_LAYOUTS_CLOSED.json", check["all_layouts_closed_sha256"]),
                         ("FINAL/ANALYSIS.json", check["analysis_sha256"]), ("FINAL/READOUT.md", check["readout_sha256"])):
        if hash_file(HELDOUT / name) != digest:
            raise ValueError("V2905 final hashes do not reconcile")
    return hash_file(final)


def scope_for(ordinal):
    return RUNS / f"{HERE.name}_arm_{ordinal:04d}", f"phase-v2907-sccr-pair-arm-{ordinal:04d}"


def freeze(base, record, result_hash):
    location = PAIR / "SOURCE_READBACK.json"
    files, original_delta, local_delta = collect()
    files[str((HELDOUT / "FINAL/RESULT.json").relative_to(ROOT))] = result_hash
    for name, wanted in files.items():
        if hash_file(ROOT / name) != wanted:
            raise ValueError(f"Phase source binding changed at {name}")
    if location.exists():
        stored = inputs.read(location)
        assert stored["files"] == files
        return stored
    binding = PAIR / "SOURCE_BINDING.json"
    entry = {"files": files, "heldout_result_sha256": result_hash}
    if binding.exists():
        assert inputs.read(binding) == entry
    else:
        save(binding, entry)
    paths = [ROOT / filename for filename in (*original_delta, *local_delta)]
    with base.locks():
        record.sync([*paths, binding], "Freeze Phase V2907 paired qualification source")
        proof = record.readback([*paths, binding])
    frozen = {"files": files, "git": proof}
    save(location, frozen)
    return frozen


def bounds(path, seconds):
    if not path.exists():
        started = now()
        save(path, {"started_utc": started.isoformat(),
                    "cutoff_utc": (started + timedelta(seconds=seconds)).isoformat()})
    return datetime.fromisoformat(inputs.read(path)["cutoff_utc"])


def allowance(cutoff, seconds):
    return min(seconds, (cutoff - now()).total_seconds())


def prepare(scope, ordinal, key, anchor, committed, heldout, split):
    scope.mkdir(exist_ok=True)
    settings = {"assignment_id": key, "split": split, "ordinal": ordinal,
                "heldout_result_sha256": heldout,
                "prefix_anchor": str(anchor.relative_to(ROOT)) if anchor else None}
    if split == "sccr_pair":
        settings["qualification_sha256"] = hash_file(PAIR / "QUALIFICATION_PASS.json")
    location = scope / "ARM.json"
    if location.exists():
        assert inputs.read(location) == settings
    else:
        save(location, settings)
    files = {**committed["files"], str(location.relative_to(ROOT)): hash_file(location)}
    receipt = {"files": files, "git": committed["git"]}
    target = scope / "SOURCE_READBACK.json"
    if target.exists():
        assert inputs.read(target) == receipt
    else:
        save(target, receipt)


def simulate(base, scope, unit, ordinal, assignment, cutoff, split):
    restore = scope / "PRIOR_REVIEW_GATE"
    with base.locks():
        if (PAIR / "PAUSE").exists() or not REVIEW.is_file():
            raise ValueError("The V2907 review gate is missing or its queue is paused")
        assert not restore.exists() and not (scope / "QUEUE.once").exists()
        if allowance(cutoff, ARM_SECONDS + ARCHIVE_SECONDS) < ARM_SECONDS + ARCHIVE_SECONDS:
            raise TimeoutError("The original block lacks a complete arm and archive allowance")
        save(scope / "QUEUE.once", {"assignment_id": assignment, "split": split, "unit": unit,
                                   "ordinal": ordinal, "cpu2_cap_seconds": ARM_SECONDS,
                                   "wall_start_utc": now().isoformat(), "layout_cutoff_utc": cutoff.isoformat()})
        REVIEW.rename(restore)

    disposition = {"assignment_id": assignment, "return_code": 1}
    try:
        command = base.service_environment()
        command[1] = "LD_LIBRARY_PATH=" + str(MESA) + ":" + command[1].split("=", 1)[1]
        command[-1:] = [str(HERE / "capture.py"), str(scope)]
        launcher = ROOT / "experiments/phase_cpu_partition/launch.sh"
        subprocess.run([str(launcher), "2", unit, f"{ARM_SECONDS}s", *command],
                       check=True, timeout=20)
        from time import monotonic, sleep

        deadline = monotonic() + ARM_SECONDS + 20
        while monotonic() < deadline:
            service = service_state(unit)
            if service.get("MainPID", "0") != "0" and not (scope / "OWNED_CHILD").exists():
                save(scope / "OWNED_CHILD", {"unit": unit, "pid": int(service["MainPID"])})
            if service.get("ActiveState") not in {"active", "activating", "deactivating", "reloading"}:
                disposition["service"] = service
                break
            sleep(1.)
        else:
            raise TimeoutError("V2907 qualification arm wall limit elapsed")
        terminal = scope / "drive/RESULT.json"
        if terminal.is_file():
            disposition["return_code"] = int(inputs.read(terminal)["classification"] == "technical_censor")
    except (OSError, TimeoutError, subprocess.SubprocessError) as error:
        disposition["service_error"] = type(error).__name__
    finally:
        if service_state(unit).get("ActiveState") in {"active", "activating", "deactivating", "reloading"}:
            subprocess.run(["systemctl", "--user", "stop", unit], check=True, timeout=30)
        with base.locks():
            if not REVIEW.exists():
                REVIEW.write_bytes(restore.read_bytes())
            drive = scope / "drive"
            if not any((drive / name).exists() for name in ("RESULT.json", "FAILURE.json")):
                drive.mkdir(exist_ok=True)
                save(drive / "FAILURE.json", {"assignment_id": assignment, "classification": "technical_censor",
                     "independent_audit_complete": False, "reason": "service_ended_without_terminal_record"})
            with (scope / "SERVICE.console").open("xb") as stream:
                subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                               stdout=stream, timeout=20, check=False)
            save(scope / "QUEUE_EXIT", disposition)


def service_state(unit):
    output = subprocess.run(["systemctl", "--user", "show", unit, "--no-pager",
                             "--property=ActiveState,SubState,MainPID,Result,ExecMainStatus"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=8)
    return dict(line.split("=", 1) for line in output.stdout.splitlines() if "=" in line)


def escrow(scope, unit, cutoff):
    receipt = scope / "ESCROW/REMOTE_CLOSURE.json"
    if not receipt.exists():
        remaining = allowance(cutoff, ARCHIVE_SECONDS)
        if remaining <= 0:
            raise TimeoutError("The initial V2907 archive window expired")
        subprocess.run([sys.executable, "-B", str(HERE / "draft_archive.py"), str(scope), unit],
                       timeout=remaining, check=True)
    row = inputs.read(receipt)
    terminal = scope / "ESCROW/TERMINAL_READBACK.json"
    assert row["draft"] and hash_file(terminal) == row["terminal_sha256"]
    assert row["verified_members"] >= len(MATERIALS) and row["verified_blocks"] > 0
    return inputs.read(terminal), row


def run_arm(base, ordinal, task, method, split, anchor, source, heldout, cutoff, active_ordinals):
    scope, unit = scope_for(ordinal)
    assignment = f"{task}__{method}"
    if not (scope / "QUEUE.once").exists():
        size = sum(path.stat().st_size for index in active_ordinals for path in scope_for(index)[0].rglob("*")
                   if path.is_file() and not path.is_symlink())
        if size >= ACTIVE_CACHE_BYTES:
            raise ValueError("The active V2907 block reached its registered cache limit")
        prepare(scope, ordinal, assignment, anchor, source, heldout, split)
        simulate(base, scope, unit, ordinal, assignment, cutoff, split)
    if not (scope / "QUEUE_EXIT").is_file():
        raise RuntimeError("An original V2907 claim needs ownership reconciliation")
    terminal, remote = escrow(scope, unit, cutoff)
    assert terminal["assignment_id"] == remote["assignment_id"] == assignment
    seal = {"assignment_id": assignment, "scope": str(scope.relative_to(ROOT)),
            "release_id": remote["release_id"], "receipt_sha256": hash_file(scope / "ESCROW/REMOTE_CLOSURE.json")}
    return terminal, scope, seal


def qualify(base, source, heldout):
    completed, anchors = [], {}
    window = bounds(PAIR / "ORIGINAL_WINDOW.json", TOTAL_SECONDS)
    arms = [(task, method) for task in QUALIFICATION_TASKS for method in METHODS]
    for ordinal, (task, method) in enumerate(arms, 1):
        if (PAIR / "PAUSE").exists():
            return
        cutoff = min(window, bounds(PAIR / f"{task}_QUALIFICATION_WINDOW.json", BLOCK_SECONDS))
        anchor = anchors.get(task)
        block = range(ordinal - (ordinal - 1) % 2, ordinal - (ordinal - 1) % 2 + 2)
        terminal, scope, seal = run_arm(base, ordinal, task, method, "qualification", anchor, source, heldout,
                                        cutoff, block)
        outcome = terminal["classification"]
        if outcome in VALID_OUTCOMES:
            assert terminal["independent_audit_complete"] and terminal["native"]["retained_stop_verified"]
            if anchor is None:
                anchors[task] = scope / "drive/vehicle"
            else:
                assert inputs.read(scope / "drive/PAIR_AUDIT.json")["paired_prefix"]["prefix_frames"] == 441
        elif outcome == "unexecuted":
            assert terminal["termination"] == "common_start_refused" and terminal["vehicle_steps"] == 0
        else:
            raise ValueError(f"V2907 qualification arm {ordinal} stopped on independently retained technical evidence")
        completed.append(seal)
    save(PAIR / "QUALIFICATION_CAPTURE_CLOSED.json", {"closed": True, "arms": completed})


def formal(base, source, heldout):
    qualification = inputs.read(PAIR / "QUALIFICATION_PASS.json")
    if not qualification["passed"]:
        raise ValueError("V2907 formal arms require passed independent qualification")
    window = datetime.fromisoformat(inputs.read(PAIR / "ORIGINAL_WINDOW.json")["cutoff_utc"])
    blocks = defaultdict(list)
    pair = RegisteredInputs()
    for ordinal, (task, method) in enumerate(pair.formal_order, 9):
        blocks[pair.tasks[task]["layout_id"]].append((ordinal, task, method))
    assert len(blocks) == 16 and all(len(rows) == 6 for rows in blocks.values())
    for layout, rows in blocks.items():
        closure = PAIR / f"{layout}_FORMAL_CLOSURE.json"
        if closure.exists():
            assert [row["assignment_id"] for row in inputs.read(closure)["arms"]] == [
                f"{task}__{method}" for _, task, method in rows]
            continue
        if (PAIR / "PAUSE").exists():
            return
        cutoff = min(window, bounds(PAIR / f"{layout}_FORMAL_WINDOW.json", BLOCK_SECONDS))
        anchors, seals = {}, []
        for ordinal, task, method in rows:
            if (PAIR / "PAUSE").exists():
                return
            anchor = anchors.get(task)
            terminal, scope, seal = run_arm(base, ordinal, task, method, "sccr_pair", anchor, source, heldout,
                                            cutoff, [row[0] for row in rows])
            outcome = terminal["classification"]
            if outcome in VALID_OUTCOMES:
                assert terminal["independent_audit_complete"] and terminal["native"]["retained_stop_verified"]
                if anchor is not None:
                    assert inputs.read(scope / "drive/PAIR_AUDIT.json")["paired_prefix"]["prefix_frames"] == 441
                anchors.setdefault(task, scope / "drive/vehicle")
            elif outcome == "unexecuted":
                assert terminal["termination"] == "common_start_refused" and terminal["vehicle_steps"] == 0
            else:
                raise RuntimeError(f"V2907 formal arm {ordinal} stopped on independently retained technical evidence")
            seals.append(seal)
        save(closure, {"layout_id": layout, "arms": seals})
    final = PAIR / "FORMAL_LAYOUTS_CLOSED.json"
    if not final.exists():
        save(final, {"registered_layouts": 16, "registered_arms": 96, "layout_sha256": {
            layout: hash_file(PAIR / f"{layout}_FORMAL_CLOSURE.json") for layout in blocks}})


def main():
    assert os.sched_getaffinity(0) == {5}
    from experiments.v2858_confirmation_g2_entry import launch

    signal.signal(signal.SIGTERM, launch.interrupted)
    signal.signal(signal.SIGINT, launch.interrupted)
    with (PAIR / "SUPERVISOR.lock").open("ab") as own, (HELDOUT / "SUPERVISOR.lock").open("rb") as old:
        fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(old, fcntl.LOCK_SH | fcntl.LOCK_NB)
        final = bind_final()
        base, record = transport()
        source = freeze(base, record, final)
        if not (PAIR / "QUALIFICATION_CAPTURE_CLOSED.json").exists():
            qualify(base, source, final)
        if (PAIR / "QUALIFICATION_CAPTURE_CLOSED.json").is_file() and not (PAIR / "PAUSE").exists():
            subprocess.run(["/usr/bin/taskset", "-c", "6", sys.executable, "-B", str(HERE / "qualification.py")],
                           check=True, timeout=120)
        if (PAIR / "QUALIFICATION_PASS.json").is_file():
            formal(base, source, final)
        if (PAIR / "FORMAL_LAYOUTS_CLOSED.json").is_file() and not (PAIR / "PAUSE").exists():
            subprocess.run(["/usr/bin/taskset", "-c", "6", sys.executable, "-B", str(HERE / "final_readout.py")],
                           check=True, timeout=600)


if __name__ == "__main__":
    main()
