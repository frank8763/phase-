"""Own the first registered formal G3 arm and preserve its layout cutoff."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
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

RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
UNIT = "phase-v2889-confirmation-g3-development-entry"
ASSIGNMENT = "D101_static__RP-CCR"
PREP = RUNS / "v2888_confirmation_g3_live_backend"
CLOSURE = RUNS / "phase-v2888-confirmation-g3-saved-worker-20261208-transport/REMOTE_CLOSURE.json"
GATE = ROOT / "REVIEW_PENDING"


def freeze(base, record):
    assert inputs.read(CLOSURE)["verified_members"] > 0
    assert inputs.read(PREP / "drive/RESULT.json")["profile_exact"]
    registered = inputs.read(RUNS / "v2886_confirmation_g3_development_plan/CHECK.json")
    first = registered["development_batches_in_registered_order"][0]
    assert first["layout_id"] == "D101" and first["assignment_ids"][0] == ASSIGNMENT
    source = inputs.read(PREP / "SOURCE_READBACK.json")["files"]
    files = [HERE / "PROTOCOL.md", *sorted(HERE.glob("*.py")), CLOSURE,
             RUNS / "v2886_confirmation_g3_development_plan/CHECK.json"]
    for path in files:
        source[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, sha in source.items():
        assert inputs.digest((ROOT / name).read_bytes()) == sha, name
    binding = OUT / "SOURCE_BINDING.json"
    record.save(binding, inputs.encode({"files": source}))
    with base.locks():
        record.sync([*files, binding], "Freeze the first Phase V2852 G3 development assignment")
        proof = record.readback([*files, binding])
        record.save(OUT / "SOURCE_READBACK.json", inputs.encode({"files": source, "git": proof}))


def main():
    assert os.sched_getaffinity(0) == {5}
    OUT.mkdir(exist_ok=True)
    base, record = transport()
    assert not (OUT / "QUEUE.once").exists()
    freeze(base, record)
    service.UNIT, service.OUT = UNIT, OUT
    signal.signal(signal.SIGTERM, service.interrupted)
    signal.signal(signal.SIGINT, service.interrupted)
    backup = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert not backup.exists() and service.state().get("ActiveState") in (None, "inactive")
        assert GATE.is_file()
        now = datetime.now(timezone.utc)
        service.write(OUT / "QUEUE.once", {"assignment_id": ASSIGNMENT, "split": "development",
            "formal_assignments_claimed": 1, "unit": UNIT, "wall_start_utc": now.isoformat(),
            "layout_cutoff_utc": (now + timedelta(seconds=42000)).isoformat(), "cpu2_cap_seconds": 2400})
        GATE.rename(backup)
    final = {"assignment_id": ASSIGNMENT, "return_code": 1}
    try:
        commands = base.service_environment()
        commands[-1] = str(HERE / "check.py")
        subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", UNIT, "2400s", *commands],
                       check=True, timeout=20)
        end = time.monotonic() + 2420
        while time.monotonic() < end:
            state = service.state()
            if int(state.get("MainPID", 0)) and not (OUT / "OWNED_CHILD").exists():
                service.record_owner(state)
            if state.get("ActiveState") not in ("active", "activating", "deactivating", "reloading"):
                break
            time.sleep(1.)
        else:
            raise TimeoutError("Formal Phase service exceeded its arm deadline")
        final["service"] = state
        result = OUT / "drive/RESULT.json"
        if result.is_file():
            data = inputs.read(result)
            final["classification"] = data["classification"]
            final["return_code"] = int(data["classification"] == "technical_censor")
    finally:
        if service.state().get("ActiveState") in ("active", "activating", "deactivating", "reloading"):
            subprocess.run(["systemctl", "--user", "stop", UNIT], check=True, timeout=30)
        with base.locks():
            assert not GATE.exists()
            GATE.write_bytes(backup.read_bytes())
            with (OUT / "SERVICE.console").open("xb") as stream:
                subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"],
                               stdout=stream, timeout=20, check=False)
            service.write(OUT / "QUEUE_EXIT", final)
    return final["return_code"]


if __name__ == "__main__":
    raise SystemExit(main())
