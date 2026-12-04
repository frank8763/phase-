"""Check a real saved packet against the common schema, without running it."""
from __future__ import annotations
import hashlib, json, math
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / "runs" / "v2281_strong_common_comparison"

def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main() -> int:
    origin_path = ROOT / "runs/v1978_rpp_first_common_round/actual/cycle_0000_origin.json"
    origin = json.loads(origin_path.read_text())
    receipt = origin["receipt"]
    packet = receipt["packet"]
    scan = receipt["scan"]
    task_registry = json.loads((ROOT / "runs/v1805_common_algorithm_registry/TASKS_METHODS_LOCKED.json").read_text())
    task = next(x["task"] for x in task_registry["tasks"] if x["task"]["task_id"] == "common_01")
    required_packet = {"body", "body_lateral", "native_tick", "sim_time", "body_measured_at",
                       "sent_at", "dynamic_discovered", "steering", "controller_memory",
                       "coupled_episode", "steering_motion_active"}
    required_scan = {"native_tick", "time", "xy", "yaw", "ranges"}
    packet_ok = set(packet) == required_packet and set(scan) == required_scan
    packet_ok &= packet["native_tick"] == scan["native_tick"] == 0
    packet_ok &= packet["sim_time"] == scan["time"] == 0.0
    packet_ok &= len(packet["body"]) == 5 and len(scan["ranges"]) == 32
    packet_ok &= all(math.isfinite(float(v)) for v in packet["body"] + scan["xy"] + [scan["yaw"]])
    common_contract = {
        "public_map": "experiments/v1331_common_static_map/PUBLIC_STATIC_GRID.json",
        "sensor_source": "experiments/v2155_sccr_full_observation_assembly/assemble.py",
        "shared_boundary": "experiments/v2182_fairness_mechanism_diagnosis/shared_interface.py",
    }
    result = {
        "protocol": "v2281_strong_common_comparison",
        "created": datetime.now(timezone.utc).astimezone().isoformat(),
        "scope": "REAL_SAVED_PACKET_SCHEMA_COMPATIBILITY_ONLY",
        "saved_origin": str(origin_path.relative_to(ROOT)),
        "origin_sha256": sha(origin_path),
        "packet_schema_match": packet_ok,
        "task_binding_match": task["task_id"] == "common_01" and task["start_xy"] == packet["body"][:2],
        "method_views": {m: {"same_packet_sha": receipt["packet_sha256"],
                             "same_task_id": task["task_id"],
                             "candidate_view_available": packet_ok}
                         for m in ["RP-CCR", "DWA", "RPP", "MPPI"]},
        "common_contract_files": {k: {"path": v, "sha256": sha(ROOT / v)} for k, v in common_contract.items()},
        "live_sensor_producer": False,
        "fresh_capture": False,
        "model_constructed": 0,
        "solver_calls": 0,
        "physics_steps": 0,
        "formal_tasks_started": 0,
        "physical_qualification": False,
        "interpretation": "Saved real evidence is schema-compatible, but it is not a live producer or a new capability task.",
    }
    (RUN / "SAVED_INPUT_COMPATIBILITY.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({"packet_schema_match": packet_ok, "live_sensor_producer": False,
                      "formal_tasks_started": 0}, ensure_ascii=False))
    return 0 if packet_ok else 1

if __name__ == "__main__":
    raise SystemExit(main())
