"""Rebuild only the V2281 RPP parameter-table binding."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2283_rpp_parameter_binding"
OLD = ROOT / "experiments/v2281_strong_common_comparison"
ROS = ROOT / "runs/v856_nav2_foundation/rootfs/opt/ros/jazzy"
HEADERS = ROOT / "runs/v1340_overnight_preparation/headers"
BINARY = OUT / "libphase_rpp_sync_registered.so"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0) == {4}
    OUT.mkdir(exist_ok=True)
    with (OUT / "BUILD_ONCE.json").open("x") as once:
        json.dump({"pid": os.getpid(), "max_seconds": 120}, once)
    original = OLD / "rpp_bridge_v3.cpp"
    original_bytes = original.read_bytes()
    old_include = b'#include "registered_parameters.inc"'
    new_include = b'#include "registered_parameters_rpp.inc"'
    assert original_bytes.count(old_include) == 1
    registered = OLD / "registered_parameters_rpp.inc"
    former = ROOT / "experiments/v1943_rpp_synchronous_native_api/registered_parameters.inc"
    assert registered.read_bytes() == former.read_bytes()

    candidate = OUT / "rpp_bridge_registered.cpp"
    candidate.write_bytes(original_bytes.replace(old_include, new_include, 1))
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
        "only_change": [old_include.decode(), new_include.decode()],
        "physics": 0,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
