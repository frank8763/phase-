"""Use the original stationary refresh with the audited south inputs."""
import hashlib
import importlib.util
import os
import sys

from dispatch import ANCHOR, AUTHORITY, COMPARISON, EXP, HERE, OUT, ROOT, load


FROZEN = EXP / "v2761_north_positive_causal_refresh"


class ScreenAuthority:
    name = "v2758_pilot_positive_stopped_root_screen"

    def __truediv__(self, member):
        assert member == "drive/RESULT.json"
        return AUTHORITY


def comparison():
    previous = sys.modules["dispatch"]
    pair = EXP / COMPARISON.name
    try:
        sys.modules["dispatch"] = load(pair / "dispatch.py", "phase_v2773_south_config")
        return load(pair / "run.py", "phase_v2773_south_pair")
    finally:
        sys.modules["dispatch"] = previous


def original():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(FROZEN / "dispatch.py", "phase_v2773_original_config")
        worker = load(FROZEN / "run.py", "phase_v2773_original_refresh")
    finally:
        sys.modules["dispatch"] = previous
    worker.OUT, worker.HERE, worker.ANCHOR = OUT, HERE, ANCHOR
    worker.PRIOR_SCREEN, worker.comparison = ScreenAuthority(), comparison
    return worker


def main():
    assert sys.argv[1:] == ["stationary", "capture"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, expected in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        planner = EXP / "v2281_strong_common_comparison/rpccr_planner.py"
        sys.path.insert(1, str(planner.parent))
        spec = importlib.util.find_spec("rpccr_planner")
        assert spec is not None and spec.origin == str(planner)
        assert manifest[str(planner.relative_to(ROOT))] == hashlib.sha256(planner.read_bytes()).hexdigest()
        original().refresh(base, manifest)


if __name__ == "__main__":
    main()
