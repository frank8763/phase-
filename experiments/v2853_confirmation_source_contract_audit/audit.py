"""Read Phase source contracts without importing any vehicle or solver modules."""

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2853_confirmation_source_contract_audit"
DESIGN = ROOT / "experiments/v2852_confirmation_redesign"
HISTORICAL = ROOT / "runs/v2824_north_offset_dynamic_pair/SOURCE_READBACK.json"
READ_BUDGET = 512 * 1024**2
SOURCES = {
    "scene": "experiments/v2706_north_dynamic_native_zero/scene.py",
    "actor": "experiments/v2299_visible_crossing_reference/scene.py",
    "runner": "experiments/v2719_north_mid_commitment/run.py",
    "proposal": "experiments/v2644_staggered_signed_native_entry/run.py",
    "observation": "experiments/v2469_dynamic_native_proposal_binding/run.py",
    "vehicle": "experiments/v858_nav2_verified/vehicle.py",
    "selection": "experiments/v2666_vertical_native_forward_physical/run.py",
    "forecast": "experiments/v2561_vertical_causal_departure_windows/run.py",
}


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save(path, value):
    raw = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    assert len(raw) < 4 * 1024**2
    with path.open("xb") as stream:
        stream.write(raw)


def freeze():
    OUT.mkdir(exist_ok=False)
    inputs = [
        HERE / "PROTOCOL.md", HERE / "audit.py", HISTORICAL,
        DESIGN / "REGISTRATION.json", DESIGN / "TASKS.json",
        DESIGN / "ASSIGNMENTS.json", DESIGN / "SOURCE_BINDINGS.json",
        DESIGN / "FREEZE_MANIFEST.json", DESIGN / "FAIR_COMPARISON.md",
        ROOT / "runs/v2852_confirmation_redesign/CHECKPOINT.json",
        ROOT / "runs/v2852_confirmation_redesign-transport/REMOTE_CLOSURE.json",
        ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json",
    ]
    inputs.extend(ROOT / path for path in SOURCES.values())
    save(OUT / "INPUT_FREEZE.json", {
        "files": {str(path.relative_to(ROOT)): sha(path) for path in inputs},
        "vehicle_authorized": False,
    })
    print(json.dumps({"inputs_frozen": len(inputs)}))


def witness(key, text):
    path = ROOT / SOURCES[key]
    matches = [(i, line.strip()) for i, line in enumerate(path.read_text().splitlines(), 1) if text in line]
    assert matches, (key, text)
    return {"path": SOURCES[key], "sha256": sha(path), "matches": matches}


def historical_inventory():
    output, consumed = [], 0
    for name, expected in sorted(read(HISTORICAL)["files"].items()):
        path = ROOT / name
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        row = {"path": name, "expected_sha256": expected}
        if path.is_symlink():
            row["status"] = "symlink_not_read"
        elif not path.is_file():
            row["status"] = "missing_local"
        elif not path.resolve().is_relative_to(ROOT):
            row["status"] = "outside_repository_not_read"
        elif consumed + path.stat().st_size > READ_BUDGET:
            row["status"] = "input_budget_not_read"
        else:
            consumed += path.stat().st_size
            row.update(bytes=path.stat().st_size, actual_sha256=sha(path))
            row["status"] = "matches" if row["actual_sha256"] == expected else "changed"
        output.append(row)
    return {"bytes_hashed": consumed, "counts": dict(Counter(row["status"] for row in output)), "entries": output}


def native_metadata():
    rows = []
    bindings = read(DESIGN / "SOURCE_BINDINGS.json")["entries"]
    for method, sources in bindings.items():
        for source in sources:
            path = ROOT / source["path"]
            if path.suffix != ".so":
                continue
            assert path.resolve().is_relative_to(ROOT) and not path.is_symlink()
            completed = subprocess.run(
                ["readelf", "--dynamic", str(path)], check=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15,
            )
            entries = []
            for line in completed.stdout.splitlines():
                match = re.search(r"\((NEEDED|SONAME|RUNPATH|RPATH)\).*\[(.*)\]", line)
                if match:
                    entries.append({"tag": match.group(1), "value": match.group(2)})
            rows.append({
                "method": method, "path": source["path"], "sha256": sha(path),
                "matches_candidate_identity": sha(path) == source["sha256"],
                "dynamic_tags": entries, "library_loaded": False,
            })
    return rows


def contracts():
    layouts = read(DESIGN / "REGISTRATION.json")["layouts"]
    base = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    changes, distances, incompatible = [], [], []
    for layout in layouts:
        changed = [index for index, (old, new) in enumerate(
            zip(base["known_rectangles"], layout["known"]["known_rectangles"], strict=True)
        ) if old != new]
        distance = math.dist(layout["start_xy"], layout["actor"]["anchor_xy"])
        changes.append({"layout_id": layout["layout_id"], "changed_rectangle_indices": changed})
        distances.append({"layout_id": layout["layout_id"], "distance_m": distance})
        if not 1.2 + 1e-8 < distance < 3.0:
            incompatible.append(layout["layout_id"])
    return {
        "changed_geometry": {
            "source_witness": witness("scene", "assert len(changes) == 2"),
            "registered_counts": dict(Counter(len(row["changed_rectangle_indices"]) for row in changes)),
            "layouts": changes,
        },
        "actor_amplitude": {
            "source_witness": witness("actor", "assert parameters['amplitude_m']==AMPLITUDE"),
            "literal_amplitude": witness("actor", "AMPLITUDE=1.10"),
            "registered_minimum_m": min(layout["actor"]["amplitude_m"] for layout in layouts),
            "registered_maximum_m": max(layout["actor"]["amplitude_m"] for layout in layouts),
        },
        "initial_visibility": {
            "source_witness": witness("actor", "RADIUS+AMPLITUDE+1e-8<from_start[0]<3.0"),
            "outside_legacy_anchor_distance_test": incompatible,
            "anchor_distances": distances,
            "scope": "The source assertion uses anchor distance. It does not establish occlusion-aware ray visibility.",
        },
        "world_orientation": {
            "source_witness": witness("runner", "actor = committed.reference.rotate.HorizontalGate"),
            "world_axis_read": witness("runner", "cells[:, 0, 1].min()"),
            "world_axis_clipping": witness("forecast", "low[:,1],high[:,1]"),
            "registered_actor_axis_counts": dict(Counter(str(layout["actor"]["axis_xy"]) for layout in layouts)),
        },
        "noise_clock": {
            "source_witness": witness("vehicle", "self.noise['lidar_call']+self.count//5"),
            "registered_contract": "reset task call offset to zero, per-tick pairing",
            "qualification": "Requires explicit new sensor adapter binding and identical-state packet checks.",
        },
        "dwa_action_domain": {
            "source_witness": witness("proposal", '"min_speed": -.1'),
            "configuration_min_speed": read(ROOT / "runs/v2294_aligned_curvature/DWA_CONFIG.json")["min_speed"],
            "registered_contract": "forward-only primary candidate capture and min_speed=0",
            "qualification": "Bind a forward proposer rather than inheriting the signed=True call.",
        },
        "decision_time": {
            "registered_wall_cap_s": 60,
            "legacy_decision_loop": witness("runner", "for decision in range(DECISIONS)"),
            "qualification": "Needs end-to-end monotonic budget enforcement including all native attempts and certificates.",
        },
        "method_scope": {
            "source_witness": witness("observation", "self.packet = {key: packet[key]"),
            "qualification": "Preserve the restricted current-view keys and bind the declared causal history access contract explicitly.",
        },
    }


def audit():
    start = time.monotonic()
    for name, expected in read(OUT / "INPUT_FREEZE.json")["files"].items():
        assert sha(ROOT / name) == expected, name
    historical = historical_inventory()
    contract = contracts()
    native = native_metadata()
    assert len(read(DESIGN / "ASSIGNMENTS.json")["assignments"]) == 672
    assert all(row["classification"] == "unexecuted" for row in read(DESIGN / "ASSIGNMENTS.json")["assignments"])
    prior = read(ROOT / "runs/v2851_confirmation_preparation_audit/BLIND_LEDGER.json")["assignments"]
    assert len(prior) == 96 and all(row["classification"] == "unexecuted" for row in prior)
    assert not (ROOT / "runs/v2852_confirmation_redesign/QUEUE.once").exists()
    result = {
        "status": "OFFLINE_AUDIT_COMPLETE_G1_RUNTIME_BINDING_PENDING",
        "historical_inventory": historical,
        "native_readelf_only": native,
        "contract_comparison": contract,
        "elapsed_s": time.monotonic() - start,
        "new_vehicle_steps": 0, "new_model_initializations": 0,
        "new_solver_calls": 0, "new_replay_steps": 0,
        "old_v2850_unexecuted": 96, "v2852_unexecuted": 672,
        "stage_accessed": False,
        "scope": "Source/data metadata audit. New runtime loader and capability evidence remain pending.",
    }
    save(OUT / "RESULT.json", result)
    print(json.dumps({
        "historical_counts": historical["counts"],
        "historical_bytes_hashed": historical["bytes_hashed"],
        "native_libraries_metadata_only": len(native),
        "registered_rectangle_change_counts": contract["changed_geometry"]["registered_counts"],
        "outside_legacy_anchor_distance_count": len(contract["initial_visibility"]["outside_legacy_anchor_distance_test"]),
        "elapsed_s": result["elapsed_s"],
        "vehicle_steps": 0,
    }))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("freeze", "audit"))
    args = parser.parse_args()
    assert os.sched_getaffinity(0) == {5}
    {"freeze": freeze, "audit": audit}[args.stage]()
