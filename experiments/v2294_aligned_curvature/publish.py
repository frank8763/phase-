"""Verify V2294 frozen inputs and independently close each physical result."""
import argparse
import fcntl
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2294_aligned_curvature"
spec = importlib.util.spec_from_file_location("phase_transport_v2294",
    ROOT / "experiments/v2283_rpp_parameter_binding/publish.py")
record = importlib.util.module_from_spec(spec)
spec.loader.exec_module(record)
CODE = [HERE / name for name in ("PROTOCOL.md", "prepare.py", "rpccr_aligned.py",
        "rpccr_search_v1.cpp", "run.py", "publish.py", "queue.sh")]
SNAPSHOT = CODE + [OUT / name for name in ("REGRESSION.json", "TASKS.json",
                                        "DWA_CONFIG.json","PREFLIGHT_REPAIR.json")]


def source():
    prior = ROOT / "runs/v2291_comparison_development/SOURCE_READBACK.json"
    binary_path = json.loads((OUT / "REGRESSION.json").read_text())["binary_file"]
    selected = SNAPSHOT + [ROOT / binary_path]
    inherited = [ROOT / name for name in json.loads(prior.read_text())["files"]]
    dependencies = [ROOT / "experiments/v1067_causal_replan_brake_reserve/kernel.py",
                    ROOT / "experiments/v1046_retreat_entry_timed_route/fast_predict.cpp",
                    ROOT / "experiments/phase_cpu_partition/launch.sh"]
    record.sync(selected, "Freeze a shared curvature limit for DWA and RP-CCR")
    proof = record.readback(selected + inherited + dependencies)
    record.save(OUT / "SOURCE_READBACK.json", record.transport.encoded(proof))


def close(method):
    scope = OUT / "open_turn" / method
    drive = scope / "drive"
    names = ("RESULT.json","FAILURE.json","REPLAY.json","TRACE_AUDIT.json","INDEPENDENT_AUDIT.json",
             "CAPABILITY_SUMMARY.json")
    evidence = [drive / name for name in names if (drive / name).exists()]
    assert (drive/"RESULT.json").exists() or (drive/"FAILURE.json").exists()
    receipt = OUT / "SOURCE_READBACK.json"
    if record.transport.run(["git","cat-file","-e",f"HEAD:{receipt.relative_to(ROOT)}"],
                            check=False).returncode:
        evidence.append(receipt)
    record.sync(evidence, f"Record {method} with the common curvature domain")
    extra = SNAPSHOT + [receipt] + [p for p in evidence if p.name == "TRACE_AUDIT.json"]
    record.archive(scope, f"phase-v2294-open-turn-{method.lower()}-20261205", extra=extra)


def main():
    assert os.sched_getaffinity(0)=={5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("source","close"))
    parser.add_argument("method", nargs="?", choices=("DWA","RP-CCR"))
    args = parser.parse_args()
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.operation=="source":
            source()
        else:
            close(args.method)


if __name__=="__main__":
    main()
