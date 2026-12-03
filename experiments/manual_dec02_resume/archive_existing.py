"""Publish existing closed assignment evidence; never runs a vehicle owner."""
import json
from pathlib import Path
from experiments.manual_dec01_remaining.recover_publication import publish_fresh
from experiments.manual_dec02_stop_archive.close import save_same

R = Path(__file__).resolve().parents[2]
OUT = R / "runs/manual_dec03_remaining_overnight_final"
TARGETS = [("PSF", "batch02_05"), ("SCCR", "batch02_10"), ("PRIEST", "batch02_09")]

def read(p): return json.loads(p.read_bytes())

def main():
    results = {}
    for method, task in TARGETS:
        owner = R / "runs" / f"manual_dec02_batch_{method.lower()}" / "assignments" / method / task
        result = read(owner / "AFTERNOON_FORMAL_RESULT.json")
        completion = read(owner / "COMPLETION.json")
        files = [p for p in owner.rglob("*") if p.is_file() and not p.is_symlink()
                 and not {"tmp", "cache", "analytical_cache", "__pycache__"}.intersection(p.relative_to(owner).parts)]
        names = sorted({str(p.relative_to(R)) for p in files})
        tag = f"phase-dec04-recovered-{method.lower()}-{task}"
        root = OUT / ("archive_" + method + "_" + task)
        summary = dict(result, commit_message=f"Recover closed {method} {task} archive",
                       release_name=f"Recovered {method} {task} formal evidence",
                       release_body="Existing closed result and task records; no numerical rerun.")
        try:
            proof = publish_fresh(root=root, tag=tag, code=names, members=names, summary=summary)
            save_same(owner / "AFTERNOON_FORMAL_REMOTE_CLOSURE.json", json.dumps(proof, sort_keys=True, separators=(",", ":")).encode() + b"\n")
            save_same(owner / "formal_sync" / "REMOTE_CLOSURE.json", json.dumps(proof, sort_keys=True, separators=(",", ":")).encode() + b"\n")
            results[method + "/" + task] = dict(passed=True, release_id=proof.get("release_id"), closure=proof)
        except Exception as exc:
            results[method + "/" + task] = dict(passed=False, error=repr(exc))
    (OUT / "ARCHIVE_EXISTING_RESULT.json").write_text(json.dumps(results, sort_keys=True, separators=(",", ":")) + "\n")
    return int(any(not x.get("passed") for x in results.values()))

if __name__ == "__main__": raise SystemExit(main())
