"""Freeze candidate adapter bytes and inspect MPPI RNG symbols without loading ELF."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from mppi_seed import ENGINE, GUARD, RNG_CORE_NAME, RNG_HELPER, seed_row

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2855_confirmation_offline_runtime_adapters"
DESIGN = ROOT / "experiments/v2852_confirmation_redesign"
CORE = "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy/lib/" + RNG_CORE_NAME
MPPI_BRIDGE = "runs/v2281_strong_common_comparison/libphase_mppi_sync_v3.so"
SAMPLER = "runs/v1319_mppi_coherent_sampling/libcoherent.so"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def symbols(name):
    path = ROOT / name
    if not path.resolve().is_relative_to(ROOT):
        raise ValueError("ELF resolved outside Phase")
    raw = subprocess.check_output(["readelf", "--dyn-syms", "--wide", str(path)],
                                  timeout=15, text=True)
    result = {}
    for line in raw.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[0].endswith(":"):
            try:
                size = int(fields[2], 0)
            except ValueError:
                continue
            result[fields[7].split("@", 1)[0]] = {
                "size": size, "type": fields[3], "section": fields[6],
            }
    return result


def main():
    assert os.sched_getaffinity(0) == {5}
    base = json.loads((DESIGN / "REGISTRATION.json").read_bytes())
    tasks = json.loads((DESIGN / "TASKS.json").read_bytes())["tasks"]
    seeds = {layout["layout_id"]: seed_row(layout["layout_id"]) for layout in base["layouts"]}
    assert len(seeds) == len({row["seed32"] for row in seeds.values()}) == 48
    reserved = [dict(seeds[task["layout_id"]], task_id=task["task_id"]) for task in tasks]
    assert len(reserved) == 144
    bridge, core, helper = (symbols(path) for path in (MPPI_BRIDGE, CORE, RNG_HELPER))
    assert "phase_mppi_create" in bridge and not any("seed" in key for key in bridge if key.startswith("phase_mppi_"))
    assert core[ENGINE] == {"size": 5000, "type": "OBJECT", "section": core[ENGINE]["section"]}
    assert core[ENGINE]["section"] != "UND" and core[GUARD]["section"] != "UND"
    assert "phase_mppi_rng_seed" in helper
    # The historical V2824 method bundle is immutable and has already
    # passed V2853 byte matching. Record its receipt rather than rerunning it.
    historical = ROOT / "runs/v2853_confirmation_source_contract_audit/drive/RESULT.json"
    seen = json.loads(historical.read_bytes())
    assert seen["historical_inventory"]["counts"] == {"matches": 1093}
    runtime_inputs = [
        CORE, RNG_HELPER, MPPI_BRIDGE, SAMPLER,
        "experiments/v2034_mppi_original_rng_object/rng.cpp",
        "experiments/v2281_strong_common_comparison/mppi_bridge_v3.cpp",
        "experiments/v2290_mppi_common_route/run.py",
        "experiments/v2032_mppi_first_common_parallel/rng_binding.py",
        "experiments/v2547_vertical_dynamic_native_zero/horizontal_axis.py",
        "experiments/v2561_vertical_causal_departure_windows/run.py",
        "experiments/v2361_crossing_periodic_constraint_tube/tube.py",
        "experiments/v2571_vertical_east_matched_short_suffix/run.py",
        "experiments/v2513_heldout_map_native_admission/scene.py",
        "experiments/v858_nav2_verified/vehicle.py",
        "experiments/v2854_confirmation_input_adapter/inputs.py",
    ]
    files = {path: sha(ROOT / path) for path in runtime_inputs}
    files.update({str(path.relative_to(ROOT)): sha(path)
                  for path in sorted(HERE.glob("*")) if path.is_file()})
    for lane in ("SCENE", "INTERFACES", "BUDGET"):
        path = OUT / f"{lane}.json"
        data = json.loads(path.read_bytes())
        assert all(data[key] == 0 for key in ("new_vehicle_steps", "new_model_loads", "new_solver_calls", "new_replays"))
        files[str(path.relative_to(ROOT))] = sha(path)
        files.update(data["result"].get("source_sha256", {}))
    out = {
        "status": "G1_CANDIDATE_SOURCE_BYTES_BOUND_LIVE_CLOSURE_PENDING",
        "historical_v2853_evidence": {"path": str(historical.relative_to(ROOT)), "sha256": sha(historical)},
        "files": files, "mppi_seed_assignments": reserved,
        "mppi_symbols": {"engine": core[ENGINE], "guard": core[GUARD], "helper": helper["phase_mppi_rng_seed"]},
        "unverified": [
            "actual native worker wiring and effective sampler/engine binding",
            "full transitive closure and actual loader paths for the assembled entry",
            "model arrays, live packets, control, stop and exact replay evidence",
        ],
    }
    raw = (json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    assert len(raw) < 1024**2
    with (OUT / "SOURCE_CANDIDATES.json").open("xb") as stream:
        stream.write(raw)
    print(f"{len(files)} offline source and check artifacts; {len(reserved)} MPPI seeds registered; no ELF loaded")


if __name__ == "__main__":
    main()
