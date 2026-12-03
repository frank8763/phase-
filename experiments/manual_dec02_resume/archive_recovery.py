"""Archive already closed formal records without rerunning any vehicle task."""
import os, sys, json
from pathlib import Path
from experiments.manual_dec02_resume import remaining_overnight as x

METHOD_TASKS = [("PSF", "batch02_05"), ("SCCR", "batch02_10"), ("PRIEST", "batch02_09")]

def main():
    x.configure()
    x.q.OUT = x.R / "runs/manual_dec03_remaining_overnight_final"
    out = x.q.OUT
    results = {}
    for method, task in METHOD_TASKS:
        label = f"archive_recovery_{method}_{task}"
        try:
            code = x.q.archive(method, task)
            results[label] = {"returncode": code, "passed": code == 0}
        except Exception as exc:
            results[label] = {"returncode": 1, "passed": False, "error": repr(exc)}
    (out / "ARCHIVE_RECOVERY_RESULT.json").write_text(json.dumps(results, sort_keys=True, separators=(",", ":")) + "\n")
    return int(any(not v["passed"] for v in results.values()))

if __name__ == "__main__":
    raise SystemExit(main())
