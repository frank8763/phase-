from pathlib import Path
import importlib.util
import json

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2828_claim_evidence_audit"
PAPER = ROOT / "docs/paper_ras/working_20261126/NORTH_STAGGERED_CLAIM_AUDIT_20261207.md"
V2827 = ROOT / "runs/v2827_staggered_dynamic_readout/drive/RESULT.json"
V2827_RECEIPT = ROOT / "runs/phase-v2827-staggered-dynamic-readout-20261206-transport/REMOTE_CLOSURE.json"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    result = OUT / "drive/RESULT.json"
    failure = OUT / "PRECLAIM_FAILURE_01.json"
    report = OUT / "NORTH_STAGGERED_CLAIM_AUDIT_20261207.md"
    report.write_text(PAPER.read_text())
    receipt_data = json.loads(V2827_RECEIPT.read_bytes())
    assert V2827.is_file()
    assert receipt_data["release_id"] == 471791379
    assert json.loads(V2827.read_bytes())["new_vehicle_steps"] == 0
    source = [*(HERE / name for name in ("PROTOCOL.md", "audit.py", "publish.py")),
              result, failure, report, V2827, V2827_RECEIPT]
    with base.locks():
        record.sync(source, "Record the north staggered claim and denominator audit")
        tag = "phase-v2828-claim-evidence-audit-20261207"
        record.archive(OUT, tag, extra=source)
    closure = ROOT / "runs" / (tag + "-transport/REMOTE_CLOSURE.json")
    proof = json.loads(closure.read_bytes())
    assert proof["verified_members"] and proof["verified_blocks"]
    for path in source:
        key = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][key] == record.transport.sha(path.read_bytes()), key
    print(json.dumps({"commit": proof["git_readback"]["commit"], "release_id": proof["release_id"],
                      "release": proof["release"], "verified_members": proof["verified_members"],
                      "verified_blocks": proof["verified_blocks"], "cleanup": proof["cleanup_candidates"]}, indent=2))
if __name__ == "__main__":
    main()
