"""Archive the immutable V2853 offline audit with a separate transport receipt."""

import importlib.util
import json
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2853_confirmation_source_contract_audit"
TAG = "phase-v2853-confirmation-source-contract-audit-20261207"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(ROOT / "experiments/v2833_staggered_terminal_unused_screen/git_transport.py").read_small_assets(record)
    load(ROOT / "experiments/v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    original_api = record.transport.api

    def api(route, *, value=None):
        if route == record.API + "/releases" and value is not None:
            value = dict(value, body="Phase V2853 offline source and interface audit for the V2852 design. Zero vehicle, model initialization, controller calls and physical replay. G1 runtime binding remains pending.")
        return original_api(route, value=value)

    record.transport.api = api
    files = [path for path in HERE.iterdir() if path.is_file()]
    files += [path for path in OUT.rglob("*") if path.is_file()]
    files += [
        ROOT / "docs/paper_ras/working_20261126/CONFIRMATION_SOURCE_GATE_V2853_20261207.md",
        ROOT / "RESEARCH_STATUS.md",
        ROOT / "docs/PHASE_20261205_OVERNIGHT.md",
    ]
    assert sum(path.stat().st_size for path in files) < 4 * 1024**2
    assert not (ROOT / "runs/v2852_confirmation_redesign/QUEUE.once").exists()
    assert not (ROOT / "runs" / (TAG + "-transport")).exists()
    for name, expected in base.read(OUT / "INPUT_FREEZE.json")["files"].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == expected, name
    with base.locks():
        record.sync(files, "Audit Phase confirmation source contracts without vehicle execution")
        record.archive(OUT, TAG, extra=files)
    closure = base.read(ROOT / "runs" / (TAG + "-transport") / "REMOTE_CLOSURE.json")
    print(json.dumps({
        "commit": closure["git_readback"]["commit"],
        "release": closure["release"],
        "verified_members": closure["verified_members"],
    }))


if __name__ == "__main__":
    main()
