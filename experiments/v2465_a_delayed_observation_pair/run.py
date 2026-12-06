"""Run the fixed delayed observation arm from a live matched reset."""
import os
import sys

from dispatch import ANCHOR, CASE, EXP, HERE, OUT, ROOT, load
from continuation import LATE, STOP, dense, base, ref
from continuation import execute as follow_schedule


def configure():
    dense.entry.OUT = OUT
    registered = ref.read(OUT / "REGISTERED_CERTIFICATES.json")
    rate = registered["late_yaw_rate_rad_s"]
    steered = load(EXP / "v2464_a_delayed_heading_matching/run.py").steered_rollout
    screen = dense.online.branch.screen
    straight = screen.predict

    def predict(setup, origin, pulse):
        if pulse == LATE:
            return steered(screen, setup, origin, pulse, rate)
        return straight(setup, origin, pulse)

    screen.predict = predict


def execute(vehicle, gate, output, task, audit=None):
    return follow_schedule(vehicle, gate, output, task, OUT, audit)


def main():
    assert sys.argv[1:] == ["delayed", "capture"]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    source = OUT / "SOURCE_READBACK.json"
    assert source.read_bytes() == (OUT / "ADMISSION_READBACK.json").read_bytes()
    for name, digest in ref.read(source)["files"].items():
        assert dense.online.branch.sha(ROOT / name) == digest, name
    configure()
    base.HERE, base.OUT = HERE, OUT
    base.SCOPE = OUT / CASE / "NAVIGATE/drive"
    base.TASKS = OUT / "CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS = ANCHOR
    base.Gate, base.execute = dense.Gate, execute
    base.main()


if __name__ == "__main__":
    main()
