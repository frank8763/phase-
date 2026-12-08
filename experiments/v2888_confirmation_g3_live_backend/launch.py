"""Run the one saved-source G3 assembly check with a readback barrier."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2858_confirmation_g2_entry import launch
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
SOURCE = RUNS / "v2883_confirmation_g3_mppi_session"
ANCHOR = RUNS / "v2860_confirmation_g2_first_probe"
QUALIFICATION = RUNS / "phase-v2885-g2-qualification-and-g3-session-20261208-transport/REMOTE_CLOSURE.json"


def main():
    assert inputs.read(QUALIFICATION)["verified_members"] > 0
    assert inputs.read(SOURCE / "drive/RESULT.json")["first_reply_exact"]
    base, record = transport()
    OUT.mkdir(exist_ok=True)
    binding = OUT / "SOURCE_BINDING.json"
    assert not (OUT / "QUEUE.once").is_file()
    files = [HERE / "PROTOCOL.md", *sorted(HERE.glob("*.py")), QUALIFICATION,
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/PROTOCOL.md",
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/select_candidate.py",
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/check.py",
             RUNS / "v2887_confirmation_g3_candidate_selection/CHECK.json"]
    frozen = inputs.read(SOURCE / "SOURCE_READBACK.json")["files"]
    selected = [ANCHOR / "drive" / name for name in ("DECISION_INPUT.json", "DECISION.json", "STANDALONE_BRAKE.json",
                                                    "RESULT.json")]
    files.extend(selected)
    for path in files:
        frozen[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, digest in frozen.items():
        assert inputs.digest((ROOT / name).read_bytes()) == digest, name
    with base.locks():
        record.save(binding, inputs.encode({"files": frozen}))
        gate = ROOT / "REVIEW_PENDING"
        with gate.open("a") as stream:
            stream.write("\nV2888 claims one bounded G3 assembly check at the original saved D101 static "
                         "RP-CCR root. Phase CPU2, both locks, 240 seconds, no model load, "
                         "physical integrations, replay, or formal assignment.\n")
        record.sync([*files, binding, gate], "Freeze the Phase G3 saved D101 solver assembly check")
        proof = record.readback([*files, binding, gate])
        record.save(OUT / "SOURCE_READBACK.json", inputs.encode({"files": frozen, "git": proof}))
    launch.HERE, launch.OUT, launch.UNIT = HERE, OUT, "phase-v2888-confirmation-g3-live-backend"
    return launch.main()


if __name__ == "__main__":
    raise SystemExit(main())
