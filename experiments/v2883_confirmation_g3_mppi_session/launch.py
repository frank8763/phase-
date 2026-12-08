"""Own one actual saved-input session after G2 closure."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2858_confirmation_g2_entry import launch
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

OUT = ROOT / "runs" / HERE.name
ANCHOR = ROOT / "runs/v2877_confirmation_g2_d101_dynamic_mppi"
G2 = ROOT / "runs/v2873_confirmation_g2_dynamic_methods/CHECKPOINT.json"


def main():
    summary = inputs.read(G2)
    assert summary["status"] == "G2_PASSED" and summary["capabilities_passed"] == 18
    base, record = transport()
    witness = inputs.read(ROOT / "runs/phase-v2877-confirmation-g2-d101-dynamic-mppi-20261208-transport/REMOTE_CLOSURE.json")
    decision = ANCHOR / "drive/DECISION.json"
    assert witness["git_readback"]["files"][str(decision.relative_to(ROOT))] == inputs.digest(decision.read_bytes())
    source = inputs.read(ANCHOR / "SOURCE_READBACK.json")["files"]
    files = [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md", OUT / "CHECK.json", OUT / "IPC_CHECK.json",
             ROOT / "experiments/v2884_confirmation_g3_episode_contract/episode.py", G2]
    for path in files:
        source[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name in ("SENSORS.json.gz", "NATIVE_TRACE.npz"):
        path = ANCHOR / "drive/vehicle" / name
        source[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, digest in source.items():
        assert inputs.digest((ROOT / name).read_bytes()) == digest, name
    binding = OUT / "SOURCE_BINDING.json"
    record.save(binding, inputs.encode({"files": source}))
    with base.locks():
        gate = ROOT / "REVIEW_PENDING"
        with gate.open("a") as stream:
            stream.write("\nAfter all 18 G2 capabilities and independent receipts, V2883 claims one isolated "
                         "saved-input MPPI session under the Phase dual locks. Two saved measured roots, "
                         "240 seconds, zero model loads, integrations, replays or formal assignments.\n")
        record.sync([*files, binding, gate], "Freeze Phase G3 persistent MPPI saved-input qualification")
        result = record.readback([*files, binding, gate])
        record.save(OUT / "SOURCE_READBACK.json", inputs.encode({"files": source, "git": result}))
    launch.HERE, launch.OUT, launch.UNIT = HERE, OUT, "phase-v2883-confirmation-g3-mppi-session"
    return launch.main()


if __name__ == "__main__":
    raise SystemExit(main())
