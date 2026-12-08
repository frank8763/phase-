"""Freeze G2 source and publish verified evidence on the Phase follow-up ref."""

import importlib.util
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
sys.path.insert(0, str(ROOT))


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def transport():
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    git = load(EXP / "v2833_staggered_terminal_unused_screen/git_transport.py")
    git.read_small_assets(record)
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    return base, record


def freeze(name):
    base, record = transport()
    scope, code = RUNS / name, EXP / name
    scope.mkdir(exist_ok=True)
    parent = RUNS / "v2867_confirmation_g2_d202_mppi"
    inherited = base.read(parent / "SOURCE_READBACK.json")["files"]
    paths = sorted(code.glob("*.py")) + [code / "PROTOCOL.md"]
    paths += sorted((scope / "INPUTS").rglob("*.json"))
    if name.startswith("v2871_"):
        paths += [parent / "QUEUE_EXIT", parent / "SERVICE.console"]
        original = parent / "drive"
        paths += [original / f"{name}.json" for name in (
            "FAILURE", "CAPABILITY_SUMMARY", "INDEPENDENT_AUDIT", "REPLAY", "DECISION",
            "DECISION_INPUT", "PREFIX_PROOF", "SOURCE_MANIFEST", "STANDALONE_BRAKE", "PUBLIC_MAP")]
        for run in (parent, RUNS / "v2866_confirmation_g2_d202_dwa"):
            for filename in ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "CONTACTS.json.gz", "SENSORS.json.gz",
                             "BODY_COMMANDS.json", "SETUP.json"):
                path = run / "drive/vehicle" / filename
                inherited[str(path.relative_to(ROOT))] = record.transport.sha(path.read_bytes())
    if name.startswith("v2869_"):
        paths.append(EXP / "v2868_confirmation_g2_d202_rpp/audit.py")
    if name.startswith("v2872_"):
        support = EXP / "v2870_confirmation_g2_dynamic_inputs"
        paths.extend(sorted(support.glob("*.py")))
        paths += [support / "PROTOCOL.md", RUNS / support.name / "SUPPORT_AUDIT.json"]
    for path in paths:
        inherited[str(path.relative_to(ROOT))] = record.transport.sha(path.read_bytes())
    for path, sha in inherited.items():
        assert record.transport.sha((ROOT / path).read_bytes()) == sha, path
    binding = scope / "SOURCE_BINDING.json"
    record.save(binding, record.transport.encoded({"files": inherited}))
    with base.locks():
        registered = [*paths, binding, ROOT / "REVIEW_PENDING"]
        record.sync(registered, f"Bind Phase G2 {name.split('_', 1)[0]} sources")
        proof = record.readback(registered)
        record.save(scope / "SOURCE_READBACK.json",
                    record.transport.encoded({"files": inherited, "git": proof}))


def archive(name, tag):
    base, record = transport()
    scope = RUNS / name
    evidence = [path for path in sorted((scope / "drive").glob("*.json"))]
    evidence += [scope / f for f in ("SOURCE_READBACK.json", "QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD",
                                    "PRIOR_REVIEW_GATE", "SERVICE.console", "CHECKPOINT.json") if (scope / f).is_file()]
    code = EXP / name
    evidence += [code / "PROTOCOL.md", *sorted(code.glob("*.py"))]
    original = RUNS / "v2867_confirmation_g2_d202_mppi" if name.startswith("v2871_") else scope
    with base.locks():
        record.sync([*evidence, ROOT / "RESEARCH_STATUS.md"], f"Record Phase G2 {name.split('_', 1)[0]} closure")
        record.archive(original, tag, extra=evidence)
        closure = base.read(RUNS / f"{tag}-transport/REMOTE_CLOSURE.json")
        assert closure["verified_members"] >= len(evidence)
        assert all(closure["git_readback"]["files"][str(path.relative_to(ROOT))] ==
                   record.transport.sha(path.read_bytes()) for path in evidence)
    print(json.dumps({"release_id": closure["release_id"], "members": closure["verified_members"],
                      "commit": closure["git_readback"]["commit"]}), flush=True)


if __name__ == "__main__":
    assert os.sched_getaffinity(0) == {5}
    operation, name, *arguments = sys.argv[1:]
    {"freeze": freeze, "archive": archive}[operation](name, *arguments)
