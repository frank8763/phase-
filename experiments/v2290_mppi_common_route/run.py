"""Use the common closed-loop supervisor with the registered MPPI solver."""
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / "experiments/v2285_rpp_brake_reobserve/run.py"
OUT = ROOT / "runs/v2290_mppi_common_route"
sys.path.insert(0, str(ROOT / "experiments/v2289_mppi_shared_route_entry"))
from check import BINARY, Solver, pilot

REFUSAL = "MPPI_REFUSED:EXECUTABLE_FILTERED_TRAJECTORY_COLLISION"


class OnlineMPPI(Solver):
    def solve(self, vehicle, goal):
        source = vehicle.scan()
        assert source["native_tick"] == vehicle.count
        scan = {key: source[key] for key in ("native_tick", "time", "xy", "yaw", "ranges")}
        state = list(vehicle.body())
        result = self.call(state, scan, goal)
        if result["status"]:
            raise RuntimeError(f"MPPI_REFUSED:{result['error']}")
        if not result["forward_domain"]:
            raise RuntimeError(f"MPPI_COMMAND_OUTSIDE_DECLARED_FORWARD_DOMAIN:{result['command']}")
        v, w = result["command"]
        # Native MPPI stores these limits in float32. Canonicalize any
        # representational excess to the identical shared actuator domain.
        v = min(0.1, v)
        w = min(v / 1.32, max(-v / 1.32, w))
        return v, w, {"native_tick": vehicle.count, "body": state, "scan": scan,
                      "command": [v, w], "native_command": result["command"],
                      "receipt_sha256": result["receipt_sha256"], "costmap_sha256": result["costmap_sha256"]}


def main():
    source = json.loads((OUT / "SOURCE_READBACK.json").read_text())["files"]
    assert source[str(DRIVER.relative_to(ROOT))] == pilot.sha(DRIVER)
    if sys.argv[1:] == ["drive"]:
        assert json.loads((OUT / "entry/RESULT.json").read_text())["first_reply"]["command"][0] >= 0.005
    spec = importlib.util.spec_from_file_location("phase_mppi_common_supervisor", DRIVER)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    # The journal audit re-enters through __file__ with the same method.
    runner.__file__ = str(Path(__file__).resolve())
    runner.OUT, runner.BRIDGE = OUT, BINARY
    runner.METHOD, runner.SOLVER = "MPPI", OnlineMPPI
    runner.COLLISION = {REFUSAL}
    return runner.main()


if __name__ == "__main__":
    sys.exit(main())
