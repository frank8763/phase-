"""Inspect native dependency metadata with readelf only, without loading ELF."""

import json
import os
import re
import subprocess
from pathlib import Path

from source_check import sha, ROOT

OUT = ROOT / "runs/v2855_confirmation_offline_runtime_adapters"
NATIVE = (
    "runs/v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.so",
    "runs/v2286_rpp_plan_retention/libphase_rpp_sync_retained_plan.so",
    "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so",
    "runs/v931_deadband_consistent_mppi/install/lib/libphase_deadband_mppi.so",
    "runs/v2034_mppi_original_rng_object/libphase_mppi_original_rng.so",
    "runs/v1319_mppi_coherent_sampling/libcoherent.so",
)


def readelf(path):
    output = subprocess.check_output(
        ["readelf", "--dynamic", "--wide", str(path)],
        stderr=subprocess.STDOUT,
        timeout=15,
        text=True,
    )
    tags = []
    for line in output.splitlines():
        match = re.search(r"\((NEEDED|SONAME|RUNPATH|RPATH)\).*?\[(.*)\]", line)
        if match:
            tags.append({"tag": match.group(1), "value": match.group(2)})
    return tags


def main():
    assert os.sched_getaffinity(0) == {5}
    rows = []
    for name in NATIVE:
        path = ROOT / name
        row = {"path": name, "present": path.is_file(), "loaded": False}
        if path.is_file():
            row.update(sha256=sha(path), dynamic_tags=readelf(path))
        rows.append(row)
    result = {
        "status": "ELF_METADATA_ONLY",
        "libraries": rows,
        "loader_runtime_unverified": True,
        "vehicle_steps": 0,
        "model_loads": 0,
        "solver_calls": 0,
        "replays": 0,
    }
    path = OUT / "ELF_CLOSURE.json"
    with path.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"files": len(rows), "elf_files": len(rows)}))


if __name__ == "__main__":
    main()
