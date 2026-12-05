"""Build the same MPPI ABI with only PathAlignCritic's point-count gate changed."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"runs/v2295_mppi_path_density"
OLD=ROOT/"experiments/v2281_strong_common_comparison"
ROS=ROOT/"runs/v856_nav2_foundation/rootfs/opt/ros/jazzy"
HEADERS=ROOT/"runs/v1340_overnight_preparation/headers"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert os.sched_getaffinity(0)=={4}
    audit=json.loads((OUT/"AUDIT.json").read_text())
    assert audit["single_variant"]["path_align_offset"]==8
    before=OLD/"registered_parameters.inc"
    source=before.read_text()
    grep='"Deadband.PathAlignCritic.offset_from_furthest", int64_t(20)'
    assert source.count(grep)==1
    target=OUT/"registered_parameters.inc"
    with target.open("x") as stream:
        stream.write(source.replace(grep,grep.replace("20","8"),1))
    # Locate the copied bridge beside the variant include so the normal
    # compiler include order binds just that table.
    bridge=OUT/"mppi_bridge_v3.cpp"
    original=OLD/"mppi_bridge_v3.cpp"
    with bridge.open("xb") as stream:
        stream.write(original.read_bytes())
    binary=OUT/"libphase_mppi_path_density.so"
    includes=[]
    for path in (ROS/"include",HEADERS/"opt/ros/jazzy/include"):
        includes.extend([path,*sorted(p for p in path.iterdir() if p.is_dir())])
    includes.extend([HEADERS/"usr/include",HEADERS/"usr/include/eigen3"])
    command=["g++","-std=c++17","-fPIC","-shared","-O2",str(bridge),
             *[part for p in includes for part in ("-I",str(p))],"-L"+str(ROS/"lib"),
             "-lnav2_costmap_2d_core","-lnav2_util_core","-lrclcpp_lifecycle","-lrclcpp",
             "-ltf2_ros","-ltf2","-lclass_loader","-lament_index_cpp",
             "-lrcpputils","-lrcutils","-o",str(binary)]
    with (OUT/"COMPILE.log").open("x") as log:
        subprocess.run(command,check=True,timeout=120,stdout=log,stderr=subprocess.STDOUT)
    with (OUT/"BUILD.json").open("x") as stream:
        json.dump({"binary_sha256":sha(binary),"old_parameter_table_sha256":sha(before),
                   "new_parameter_table_sha256":sha(target),"unchanged_bridge_sha256":sha(original),
                   "only_delta": {"PathAlignCritic.offset_from_furthest":[20,8]},
                   "plugin": "phase_deadband/DeadbandMPPI"},stream,indent=2)
    print(binary,"compiled")


if __name__=="__main__":
    main()
