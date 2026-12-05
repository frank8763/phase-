"""Keep the two frozen static search outcomes and verify their remote copies."""
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2394_north_south_static_course"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    unit = "phase-v2394-vertical-route-screen"
    deadline = time.monotonic()+170
    while not (OUT / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit])
        assert active.returncode == 0 and time.monotonic() < deadline
        time.sleep(5)
    spec = importlib.util.spec_from_file_location("phase_v2394_report", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.WAVE = "phase-v2394-vertical-course"
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base.record.transport.api = base.transport_api
    log = OUT / "SERVICE.console"
    with log.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    files = [HERE / name for name in ("PROTOCOL.md", "screen.py", "publish.py")]
    files += [ROOT / "experiments/v855_renewal_worker/SCENE_CASES.json", OUT / "QUEUE.once", OUT / "QUEUE_EXIT", OUT / "OWNED_CHILD", log]
    helper.publish(base, "readout", OUT, files)


if __name__ == "__main__":
    main()
