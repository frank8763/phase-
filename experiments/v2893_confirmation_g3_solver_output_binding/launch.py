"""Run the output-binding saved-source G3 assembly check with a readback barrier."""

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
SOURCE = RUNS / "v2889_confirmation_g3_development_entry"
ANCHOR = RUNS / "v2861_confirmation_g2_d101_rpp"
QUALIFICATION = RUNS / "phase-v2890-confirmation-g3-d101-static-rpp-20261208-transport/REMOTE_CLOSURE.json"


def main():
    assert inputs.read(QUALIFICATION)["verified_members"] > 0
    assert inputs.read(SOURCE / "drive/RESULT.json")["independent_audit_complete"]
    failure = RUNS / "v2890_confirmation_g3_d101_static_rpp/drive/FAILURE.json"
    assert inputs.read(failure)["type"] == "PermissionError"
    assert "PUBLIC_SOLVER" in inputs.read(failure)["error"]
    assert (failure.parent / "DECISIONS.jsonl").stat().st_size == 0
    base, record = transport()
    OUT.mkdir(exist_ok=True)
    binding = OUT / "SOURCE_BINDING.json"
    assert not (OUT / "QUEUE.once").is_file()
    files = [HERE / "PROTOCOL.md", *sorted(HERE.glob("*.py")), QUALIFICATION,
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/PROTOCOL.md",
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/select_candidate.py",
             ROOT / "experiments/v2887_confirmation_g3_candidate_selection/check.py",
             RUNS / "v2887_confirmation_g3_candidate_selection/CHECK.json",
             OUT / "INPUTS/drive/PUBLIC_STATIC_GRID.json", OUT / "GUARD_CHECK_EXACT/drive/RESULT.json", failure]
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
            stream.write("\nV2893 claims one bounded G3 output-binding check at the saved D101 static "
                         "RPP root. Phase CPU2, both locks, 240 seconds, no model load, "
                         "physical integrations, replay, or formal assignment.\n")
        record.sync([*files, binding, gate], "Freeze the G3 saved RPP solver output binding check")
        proof = record.readback([*files, binding, gate])
        record.save(OUT / "SOURCE_READBACK.json", inputs.encode({"files": frozen, "git": proof}))
    launch.HERE, launch.OUT, launch.UNIT = HERE, OUT, "phase-v2893-confirmation-g3-solver-output-binding"
    return launch.main()


if __name__ == "__main__":
    raise SystemExit(main())
