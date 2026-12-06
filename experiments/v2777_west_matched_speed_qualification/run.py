"""Apply the frozen V2756 qualification to both recorded west RP-CCR arms."""
import hashlib
import os
import sys

from dispatch import EXP, OUT, PARENT, ROOT, load


def scoped(source, filename, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", name + "_config")
        return load(source / filename, name)
    finally:
        sys.modules["dispatch"] = previous


class OriginalArm:
    def __init__(self, name):
        self.name = name

    def __truediv__(self, member):
        assert member == "west-rp-ccr"
        return PARENT / self.name


def evaluate(base):
    pair = scoped(EXP / "v2747_west_dynamic_paired_transfer", "run.py", "phase_v2777_west_pair")
    screen = scoped(EXP / "v2756_admitted_prefix_speed_screen", "run.py", "phase_v2777_frozen_speed_screen")
    _, capture, worker, environment = pair.modules()
    import policy

    arms = {}
    for label in ("rp-ccr", "rp-ccr-axis"):
        drive = PARENT / label / "drive"
        terminal = base.read(drive / "RESULT.json")
        assert terminal["matched_prefix_native"] == 6025 and terminal["stop_native"] == 2200
        result = screen.screen(base, pair, capture, worker, environment, policy, OriginalArm(label), "west")
        assert result["original_classification"] == terminal["classification"]
        assert sum(row["duration_native"] for row in result["segments"]) == terminal["movement_native"]
        arms[label] = result

    rpp = PARENT / "rpp/drive"
    journal = screen.json_lines(rpp / "DECISIONS.jsonl")
    requested = [{"native": row["native"], "speed_m_s": row["command"][0], "motion_native": row["motion_native"]}
                 for row in journal if row["kind"] == "motion"]
    original_rpp = base.read(rpp / "RESULT.json")
    assert sum(row["motion_native"] for row in requested) == original_rpp["movement_native"] == 6600
    return {"arms": arms, "rpp_requested_motion": requested, "new_physical_steps": 0,
            "new_proposal_calls": 0, "new_physical_replay_steps": 0, "new_formal_assignments": 0}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, digest in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        drive = OUT / "drive"
        drive.mkdir()
        try:
            data = evaluate(base)
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_physical_steps": 0, "new_proposal_calls": 0,
            }))
            raise
        base.record.save(drive / "RESULT.json", base.record.transport.encoded(data))


if __name__ == "__main__":
    main()
