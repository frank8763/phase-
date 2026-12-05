"""Bind the frozen V2357 short and long controllers to the V2332 B course."""
import fcntl
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2368_b_prospective_pair"
PARENT = ROOT / "runs/v2332_dynamic_alternate_phase"
KEY = "visible_crossing_B"
REFERENCE = PARENT / KEY / "REFERENCE/drive"
SHORT_ANCHOR = PARENT / KEY / "RP-CCR-AXIS/drive"
LONG_ANCHOR = ROOT / "runs/v2348_causal_parked_crossing_branch" / KEY / "CAUSAL-LONG-REFUGE/drive"
DECISIONS = ROOT / "runs/v2352_online_entry_trace_validation/fixture"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


legacy = load("phase_v2368_frozen_pair", ROOT / "experiments/v2357_crossing_a_paired_commitment/run.py")
legacy.OUT, legacy.REFERENCE = OUT, REFERENCE
online, ref, base, PairedGate = legacy.online, legacy.ref, legacy.base, legacy.PairedGate


def verify_source(name):
    proof = ref.read(OUT / name)
    for path, digest in proof["files"].items():
        assert online.branch.sha(ROOT / path) == digest, path


def qualify():
    legacy.preflight()
    if not ref.read(OUT / "PREFLIGHT.json")["passed"]:
        return

    audit = load("phase_v2368_local_audit", HERE / "audit.py")

    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        scratch = OUT / "ARCHIVED_LONG_AUDIT"
        scratch.mkdir(exist_ok=False)
        for name in ("vehicle", "CAPABILITY_SUMMARY.json"):
            (scratch / name).symlink_to(LONG_ANCHOR / name)
        for name in ("CAUSAL_DECISIONS.jsonl", "LONG_ATTEMPTS.jsonl", "LONG_CERTIFICATE.json"):
            (scratch / name).symlink_to(DECISIONS / name)
        entry = sys.modules[__name__]
        short = audit.check_short(SHORT_ANCHOR, entry)
        long = audit.check_long(scratch, entry)
        assert short["passed"] and long["passed"]
        online.branch.write(OUT / "AUDITOR_REHEARSAL.json", {
            "passed": True, "short": short, "long": long, "new_physical_steps": 0,
        })


def main():
    assert os.sched_getaffinity(0) == {2}
    stage, = sys.argv[1:]
    verify_source("SOURCE_READBACK.json")
    if stage == "preflight":
        qualify()
        return
    verify_source("PAIR_READBACK.json")
    if stage == "compare":
        compare = load("phase_v2368_compare", HERE / "compare.py")
        compare.main(sys.modules[__name__])
        return
    assert stage in {"SHORT", "LONG"}
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / KEY / stage / "drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = PARENT
    base.Gate = PairedGate

    def short(vehicle, gate, output, task):
        return online.rules.execute(vehicle, gate, output, task, base.current_origin, base.PRIOR.drive.pilot.write)

    base.execute = online.execute if stage == "LONG" else short
    base.main()


if __name__ == "__main__":
    main()
