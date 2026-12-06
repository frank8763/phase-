"""Apply signed full-pose route geometry to the preregistered candidates."""
import hashlib
import json
import os
import sys

from dispatch import EXP, HERE, OUT, ROOT, load


def main():
    assert os.sched_getaffinity(0) == {4}
    frozen = json.loads((OUT / "SOURCE_FREEZE.json").read_text())
    for name, sha in frozen["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    configuration = json.loads((HERE / "REGISTRATION.json").read_text())
    prior = ROOT / configuration["prior_geometry"]
    assert hashlib.sha256(prior.read_bytes()).hexdigest() == configuration["prior_sha256"]
    cases = json.loads(prior.read_text())["cases"]
    selected = [case for case in cases if case["status"] == configuration["required_previous_status"]]
    assert [row["task"]["task_id"] for row in selected] == configuration["case_ids"]
    source = EXP / "v2633_static_signed_pose_goal_geometry"
    dispatcher = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py")
        signed = load(source / "screen.py")
    finally:
        sys.modules["dispatch"] = dispatcher
    planner = load(EXP / "v2394_north_south_static_course/screen.py")
    signed.FLOOR = configuration["continuous_geometry_floor_m"]
    assert signed.MAX_EXPANSIONS == configuration["maximum_expansions_per_case"]
    outcomes = {}
    for case in selected:
        key = case["task"]["task_id"]
        outcomes[key] = signed.geometric_search(case, planner)
        print(key, outcomes[key]["status"], flush=True)
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"cases": outcomes, "prior_status_preserved": True, "physical_authority": False,
                   "new_physical_steps": 0, "new_formal_outcomes": 0}, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
