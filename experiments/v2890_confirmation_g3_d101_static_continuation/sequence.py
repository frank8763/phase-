"""Complete the D101 static formal arms with one claim per frozen slot."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2858_confirmation_g2_entry import launch as service
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport


RUNS, CODE = ROOT / "runs", ROOT / "experiments"
PARENT = RUNS / "v2889_confirmation_g3_development_entry"
ANCHOR = "phase-v2889-confirmation-g3-first-development-20261208"
GRID = RUNS / "v2861_confirmation_g2_d101_rpp/INPUTS/drive/PUBLIC_STATIC_GRID.json"
ARMS = ((2890, "RPP"), (2891, "MPPI"), (2892, "DWA"))
GATE = ROOT / "REVIEW_PENDING"
OUT = RUNS / HERE.name


def paths(version, method):
    tag = f"phase-v{version}-confirmation-g3-d101-static-{method.lower()}-20261208"
    return CODE / tag.removeprefix("phase-").removesuffix("-20261208").replace("-", "_"), (
        RUNS / tag.removeprefix("phase-").removesuffix("-20261208").replace("-", "_")), tag


def receipt(tag):
    return RUNS / f"{tag}-transport/REMOTE_CLOSURE.json"


def closed(scope, label):
    proof = inputs.read(receipt(label))
    record = scope / "drive/RESULT.json"
    data = inputs.read(record)
    assert inputs.read(scope / "QUEUE_EXIT")["return_code"] == 0
    assert data["classification"] in ("strict_arrival", "safety_refusal", "bounded_nonarrival")
    assert data["independent_audit_complete"] and proof["verified_members"] > 0
    assert proof["git_readback"]["files"][str(record.relative_to(ROOT))] == inputs.digest(record.read_bytes())
    return data


def prepare(base, record):
    files = [HERE / "PROTOCOL.md", HERE / "sequence.py"]
    prior = inputs.read(PARENT / "SOURCE_READBACK.json")["files"]
    for arm in ARMS:
        code, scope, _ = paths(*arm)
        assert not (scope / "QUEUE.once").exists()
        scope.mkdir(exist_ok=True)
        wrapper = code / "check.py"
        files.append(wrapper)
        if arm[1] in ("RPP", "MPPI"):
            relative = scope / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
            relative.parent.mkdir(parents=True, exist_ok=True)
            if not relative.exists():
                record.save(relative, GRID.read_bytes())
            assert relative.read_bytes() == GRID.read_bytes()
            files.append(relative)
    for path in files:
        prior[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, sha in prior.items():
        assert inputs.digest((ROOT / name).read_bytes()) == sha, name
    binding = OUT / "STATIC_SOURCE_BINDING.json"
    record.save(binding, inputs.encode({"files": prior}))
    with base.locks():
        record.sync([*files, binding], "Freeze Phase G3 D101 remaining static development arms")
        proof = record.readback([*files, binding])
        for arm in ARMS:
            _, scope, _ = paths(*arm)
            record.save(scope / "SOURCE_READBACK.json", inputs.encode({"files": prior, "git": proof}))
        record.save(OUT / "SOURCES_READY.json", inputs.encode({"commit": proof["commit"], "arms": len(ARMS)}))


def run_capture(base, code, scope, unit, assignment, cutoff):
    service.UNIT, service.OUT = unit, scope
    backup = scope / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert service.state().get("ActiveState") in (None, "inactive")
        assert GATE.is_file() and not backup.exists()
        now = datetime.now(timezone.utc)
        assert now + timedelta(seconds=2400) < cutoff
        service.write(scope / "QUEUE.once", {"assignment_id": assignment, "unit": unit, "split": "development",
            "formal_assignments_claimed": 1, "wall_start_utc": now.isoformat(),
            "layout_cutoff_utc": cutoff.isoformat(), "cpu2_cap_seconds": 2400})
        GATE.rename(backup)
    final = {"assignment_id": assignment, "return_code": 1}
    try:
        command = base.service_environment()
        command[-1] = str(code / "check.py")
        subprocess.run([str(CODE / "phase_cpu_partition/launch.sh"), "2", unit, "2400s", *command],
                       check=True, timeout=20)
        end = time.monotonic() + 2420
        while time.monotonic() < end:
            state = service.state()
            if int(state.get("MainPID", 0)) and not (scope / "OWNED_CHILD").exists():
                service.record_owner(state)
            if state.get("ActiveState") not in ("active", "activating", "deactivating", "reloading"):
                break
            time.sleep(1.)
        else:
            raise TimeoutError("D101 continuation exceeded the arm wall deadline")
        final["service"] = state
        result = scope / "drive/RESULT.json"
        if result.is_file():
            final["classification"] = inputs.read(result)["classification"]
            final["return_code"] = int(final["classification"] == "technical_censor")
    finally:
        if service.state().get("ActiveState") in ("active", "activating", "deactivating", "reloading"):
            subprocess.run(["systemctl", "--user", "stop", unit], check=True, timeout=30)
        with base.locks():
            assert not GATE.exists()
            GATE.write_bytes(backup.read_bytes())
            with (scope / "SERVICE.console").open("xb") as stream:
                subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                               stdout=stream, timeout=20, check=False)
            service.write(scope / "QUEUE_EXIT", final)


def archive(base, record, claim, scope, tag):
    assert not receipt(tag).exists()
    result = scope / "drive/RESULT.json"
    if not result.is_file():
        result = scope / "drive/FAILURE.json"
    data = inputs.read(result)
    assert data["assignment_id"] == claim
    checkpoint = scope / "CHECKPOINT.json"
    record.save(checkpoint, inputs.encode({"assignment_id": claim, "classification": data["classification"],
                "record_sha256": inputs.digest(result.read_bytes()), "independent_audit_complete":
                data["independent_audit_complete"]}))
    research = ROOT / "RESEARCH_STATUS.md"
    with research.open("a") as stream:
        stream.write(f"\n{scope.name.split('_')[0].upper()} 完成原 G3 开发分配 {claim}，终态 "
                     f"{data['classification']}，详情见 runs/{scope.name}/CHECKPOINT.json。留出保持未执行。\n")
    files = [checkpoint, *sorted((scope / "drive").glob("*.json"))]
    files.extend(scope / item for item in ("SOURCE_READBACK.json", "QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD",
                                          "PRIOR_REVIEW_GATE", "SERVICE.console") if (scope / item).is_file())
    with base.locks():
        record.sync([*files, research], f"Close registered Phase development {claim}")
        record.archive(scope, tag, extra=files)


def main():
    assert os.sched_getaffinity(0) == {5}
    import signal

    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    closed(PARENT, ANCHOR)
    cutoff = datetime.fromisoformat(inputs.read(PARENT / "QUEUE.once")["layout_cutoff_utc"])
    base, record = transport()
    OUT.mkdir(exist_ok=True)
    plan = inputs.read(RUNS / "v2886_confirmation_g3_development_plan/CHECK.json")
    methods = [f"D101_static__{method}" for _, method in ARMS]
    assert plan["development_batches_in_registered_order"][0]["assignment_ids"][1:4] == methods
    if not (OUT / "SOURCES_READY.json").exists():
        prepare(base, record)
    previous = PARENT, ANCHOR
    for arm, assignment in zip(ARMS, methods, strict=True):
        closed(*previous)
        code, scope, tag = paths(*arm)
        if not receipt(tag).exists():
            if not (scope / "QUEUE_EXIT").exists():
                run_capture(base, code, scope, tag.removesuffix("-20261208"), assignment, cutoff)
            archive(base, record, assignment, scope, tag)
        closed(scope, tag)
        previous = scope, tag
    record.save(OUT / "STATIC_CHECKPOINT.json", inputs.encode({
        "status": "FIRST_D101_STATIC_BLOCK_CLOSED", "formal_development_closed": 4,
        "next_assignment": "D101_dynamic_A__RP-CCR", "held_out_unexecuted": 560,
        "layout_cutoff_utc": cutoff.isoformat()}))


if __name__ == "__main__":
    main()
