"""Apply the frozen V2317 independent auditor to the repaired entry."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "experiments/v2317_crossing_reacquire"),
                str(ROOT / "experiments/v2315_adaptive_crossing")]
from adaptive import load

prior = load("frozen_v2317_audit", ROOT / "experiments/v2317_crossing_reacquire/audit.py")

if __name__ == "__main__":
    if sys.argv[1:] == ["--import-check"]:
        assert callable(prior.audit)
        print("STANDALONE_AUDIT_ENTRY_IMPORT_OK")
    else:
        assert len(sys.argv) == 2
        output = Path(sys.argv[1])
        result = prior.audit(output)
        with (output / "TRAJECTORY_AUDIT.json").open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
        assert result["passed"]
