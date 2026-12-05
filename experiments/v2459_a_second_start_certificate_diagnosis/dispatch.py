"""Authorize the protected diagnostic and retain both entry and compute evidence."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs" / HERE.name
WAVE = "phase-v2459-a-second-start-certificate-diagnosis"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    helper = load(ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    transfer = load(ROOT / "experiments/v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    assert (ROOT / "runs/v2458_a_second_start_audit_recovery/QUEUE_EXIT").read_text().strip() == "1"
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    first = OUT / "DIRECT_ENTRY_REFUSED.console"
    log = subprocess.check_output(["journalctl", "--user-unit=phase-v2459-a-second-start-certificate-probe.service",
                                   "--no-pager", "-o", "cat"])
    assert b"PAUSED_PENDING_USER_REVIEW" in log
    record.save(first, log)
    source = [once, first, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    frozen = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the second A initial-certificate comparison", frozen)
    ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
        ready.rename(saved)
    try:
        console = helper.invoke(base, "saved-first-packet", "compute", 90)
    finally:
        with base.locks():
            assert not ready.exists()
            saved.rename(ready)
    helper.publish(base, "readout", OUT, [*source, frozen, console, OUT / "OWNED_CHILD"])
    assert (OUT / "drive/RESULT.json").is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
