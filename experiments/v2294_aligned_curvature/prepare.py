"""Generate the two exact-source derivatives, compile and verify action bounds."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2294_aligned_curvature"
PARENT = ROOT / "experiments/v2281_strong_common_comparison"
OLD_OUT = ROOT / "runs/v2291_comparison_development"
BOUND = 1 / 1.32


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replace_once(source, pattern, replacement):
    assert source.count(pattern) == 1, pattern
    return source.replace(pattern, replacement)


def generate():
    cap = math.atan(0.6 * BOUND)
    angles = (-cap, -cap/2, 0., cap/2, cap)
    table = ", ".join(repr(angle) for angle in angles)
    cpp = " double targets[5]={-.42722137342572125,-.21361068671286063,0,.21361068671286063,.42722137342572125};"
    py = " targets=np.linspace(-.42722137342572125,.42722137342572125,5);profile=[]"
    with (HERE / "rpccr_search_v1.cpp").open("x") as stream:
        stream.write(replace_once((PARENT/"rpccr_search_v1.cpp").read_text(), cpp,
                                  f" double targets[5]={{{table}}};"))
    planner = replace_once((PARENT / "rpccr_planner.py").read_text(), py,
                           f" targets=({table});profile=[]")
    planner = replace_once(planner, "runs/v2281_strong_common_comparison/analysis_cache",
                           "runs/v2294_aligned_curvature")
    with (HERE / "rpccr_aligned.py").open("x") as stream:
        stream.write(planner)
    with (OUT / "TASKS.json").open("xb") as target:
        target.write((OLD_OUT / "TASKS.json").read_bytes())
    cfg = json.loads((ROOT / "runs/v1806_dwa_common_phase/REFERENCE_CONFIG.json").read_text())
    cfg["maximum_curvature"] = BOUND
    with (OUT / "DWA_CONFIG.json").open("x") as stream:
        json.dump(cfg, stream, indent=2, sort_keys=True)
    return angles


def packet_from_saved(drive, tick):
    rows = json.loads((drive / "profile/RPCCR_LIVE_INPUTS.json").read_text())
    row = next(item for item in rows if item["native_tick"] == tick)
    when = row["steering"]["measured_at"]
    return dict(row, sim_time=when, body_measured_at=when, sent_at=when, dynamic_discovered=False)


def offline_regression(angles):
    from rpccr_aligned import construct

    drive = OLD_OUT / "open_turn/RP-CCR/drive"
    goal = json.loads((OUT / "TASKS.json").read_text())["tasks"]["open_turn"]["goal_xy"]
    setup = json.loads((drive / "vehicle/SETUP.json").read_text())
    original = json.loads((drive / "profile/RPCCR_LIVE_PROFILE_PROOF.json").read_text())
    result = construct(setup, packet_from_saved(drive,0), None, goal, wall_s=60, max_expansions=300000)
    assert result["passed"] and all(result["checks"].values()), result["status"]
    assert any(abs(math.tan(a["target"])/0.6)>BOUND for a in original["actions"])
    assert all(a["target"] in angles for a in result["actions"])
    legal = all(abs(w)<=abs(v)/1.32+1e-12 for v,w,_ in result["planned_body_requests"])
    assert legal
    binary, = (OUT / "analytical_cache").glob("*.so")
    proof = {
        "binary_file": str(binary.relative_to(ROOT)), "binary_sha256": sha(binary),
        "curvature_limit_inverse_m": BOUND, "targets_rad": angles,
        "original_actions": original["actions"], "aligned_actions": result["actions"],
        "aligned_minimum_predicted_clearance_m": result["minimum_raw_m"],
        "unchanged_required_raw_m": result["required_raw_m"],
        "full_profile_checks": result["checks"], "all_regenerated_commands_in_domain": legal,
        "aligned_analytical_ticks": result["analytical_native"],
        "physical_steps": 0, "formal_task": False,
        "recorded_source_sha256": {str(p.relative_to(ROOT)):sha(p) for p in
                                  (drive/"profile/RPCCR_LIVE_INPUTS.json", drive/"vehicle/SETUP.json")},
    }
    with (OUT/"REGRESSION.json").open("x") as stream:
        json.dump(proof,stream,indent=2,allow_nan=False)
    print("profile checks passed", result["analytical_native"], result["minimum_raw_m"], binary.name)


def main():
    assert os.sched_getaffinity(0)=={4}
    offline_regression(generate())


if __name__=="__main__":
    main()
