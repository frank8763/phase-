"""Rebuild the registered RPP bridge with persistent unchanged plans."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2286_rpp_plan_retention"
OLD = ROOT / "experiments/v2281_strong_common_comparison"
ROS = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy"
HEADERS = ROOT / "runs/v1340_overnight_preparation/headers"
BINARY = OUT / "libphase_rpp_sync_retained_plan.so"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0) == {4}
    OUT.mkdir(exist_ok=True)
    with (OUT / "BUILD_ONCE.json").open("x") as once:
        json.dump({"pid": os.getpid(), "max_seconds": 120}, once)
    original = ROOT / "runs/v2283_rpp_parameter_binding/rpp_bridge_registered.cpp"
    original_bytes = original.read_bytes()
    member = b'Goal goal;unsigned long long calls'
    call = b'h->controller->setPlan(plan);'
    assert original_bytes.count(member) == original_bytes.count(call) == 1
    registered = OLD / "registered_parameters_rpp.inc"
    former = ROOT / "experiments/v1943_rpp_synchronous_native_api/registered_parameters.inc"
    assert registered.read_bytes() == former.read_bytes()

    candidate = OUT / "rpp_bridge_retained_plan.cpp"
    candidate.write_bytes(original_bytes.replace(
        member, b"std::vector<double> previous_path;" + member, 1
    ).replace(call, b"""const auto elements = static_cast<size_t>(poses) * 3;
  if (h->previous_path.size() != elements ||
      !std::equal(h->previous_path.begin(), h->previous_path.end(), path_xyyaw)) {
    h->controller->setPlan(plan);
    h->previous_path.assign(path_xyyaw, path_xyyaw + elements);
  }""", 1))
    includes = [ROS / "include", HEADERS / "opt/ros/jazzy/include"]
    command = ["g++", "-std=c++17", "-fPIC", "-shared", "-O2", str(candidate)]
    for directory in includes:
        for path in [directory, *sorted(p for p in directory.iterdir() if p.is_dir())]:
            command.extend(["-I", str(path)])
    for path in [HEADERS / "usr/include", HEADERS / "usr/include/eigen3", OLD]:
        command.extend(["-I", str(path)])
    command += ["-L" + str(ROS / "lib"), "-lnav2_regulated_pure_pursuit_controller",
                "-lnav2_costmap_2d_core", "-lnav2_util_core", "-lrclcpp_lifecycle",
                "-lrclcpp", "-ltf2_ros", "-ltf2", "-o", str(BINARY)]
    with (OUT / "COMPILE.log").open("x") as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    dependencies = [original, registered, candidate,
                    ROOT / "experiments/v1338_rpp_executable_pair/executable_rpp.cpp",
                    ROOT / "experiments/v1338_rpp_executable_pair/project_pair.hpp",
                    ROS / "lib/libnav2_regulated_pure_pursuit_controller.so"]
    (OUT / "BUILD_RESULT.json").write_text(json.dumps({
        "binary_sha256": sha(BINARY),
        "source_sha256": {str(p.relative_to(ROOT)): sha(p) for p in dependencies},
        "only_change": "Set the plan at initialization and when the route changes.",
        "physics": 0,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
