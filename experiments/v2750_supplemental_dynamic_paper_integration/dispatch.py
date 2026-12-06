"""Bind the original evidence and archive an evidence-limited manuscript update."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import time

from paper import LAYOUTS, summarize, update


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WORKING = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORKING / "MANUSCRIPT.md"
SUPPLEMENT = WORKING / "SUPPLEMENTAL_DYNAMIC_REPRODUCIBILITY_20261207.md"
FIGURE = WORKING / "figures/supplemental_dynamic_transfer.svg"
WAVE = "phase-v2750-supplemental-dynamic-paper-integration"
READOUT = RUNS / "v2749_supplemental_dynamic_transfer_readout"
READOUT_WAVE = "phase-v2749-supplemental-dynamic-transfer-readout"
REFERENCE = RUNS / "v2745_supplemental_moving_audit_recovery"
ZERO = RUNS / "v2738_supplemental_dynamic_zero"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reproduction(layouts, slots):
    lines = ["# Reproducing the supplemental dynamic comparisons", "",
             "The south, west and north offset layout results each contain two actor phases and ten registered slots. "
             "Within a phase each method reproduces the same 2,200-step stationary tape and noisy lidar history. "
             "The plant timestep is 0.01 s. The dynamic obstacle has radius 0.10 m and follows a sinusoid along "
             "the registered axis with 1.10 m amplitude and 0.065 rad/s angular frequency. Actor truth is used by "
             "simulation and independent audit. The online gate receives the public strip and causal measurements.", "",
             "| Layout | Phase | Lidar seed | Phase angle (rad) | Actor center anchor (m) | Motion axis |",
             "|---|---|---:|---:|---|---|"]
    for name, phase, task in slots:
        lines.append(f"| {name} | {phase.title()} | {task['seed']} | {task['phase']:.9f} | "
                     f"{tuple(task['actor']['anchor_xy'])} | {tuple(task['actor']['axis_xy'])} |")
    lines += ["", "| Layout | Frozen source commit | Verified summary |", "|---|---|---|"]
    for layout, row in layouts.items():
        lines.append(f"| {LAYOUTS[layout]} | `{row['source_commit']}` | [Git and Release ledger]({row['release']}) |")
    lines += ["", "Each ledger retains the registry, per-slot results and archive receipts. For a downloaded Release, "
              "compare the compressed archive, index and block and member hashes against its recorded closure receipt. "
              "Use the standard-library checker in the original reproduction package.", "",
              "```sh", "python3 experiments/v2725_north_reproduction_package/verify_archive.py \\",
              "  REMOTE_CLOSURE.json ROUND.INDEX.json ROUND.tar.gz", "```", "",
              "Read `ASSIGNMENTS.json`, `SOURCE_READBACK.json`, `RESULT.json`, `REPLAY.json`, "
              "`INDEPENDENT_AUDIT.json` and `TRAJECTORY_AUDIT.json` for each executed scope. Keep the original "
              "technical and unexecuted dispositions in all denominators. For a mechanism contrast compare the "
              "exact state, actuator, contact and observation prefix, then match the proposal bytes, observation "
              "identity and predicted pose and control hashes at the same decision. The prediction floor is "
              "0.24353421020226934 m and the physical floor is 0.15 m. The original 2,200-step brake and strict "
              "terminal position, heading and speed checks apply.", "",
              "A new end-to-end run requires the pinned Phase runtime, model, saved anchors and controller "
              "bindings in the source freeze, and the original isolation and resource partition. This supplement "
              "records verification of archived bytes and the existing simulated runs. Restoration on an outside host remains untested.",
              "", "[Phase runtime and migration notes](../../../MIGRATION.md)"]
    return "\n".join(lines) + "\n"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 124500
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", READOUT_WAVE]).returncode == 0:
        assert time.monotonic() < limit
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(READOUT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "paper.py")]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            name = str(path.relative_to(ROOT))
            proof = binder.bound_git(base, path, receipt)
            assert index[name] == proof["git_readback"]["files"][name]
        sources.extend((receipt, *paths))
        return base.read(receipt), index

    result, figure = (READOUT / "drive" / name for name in ("RESULT.json", "SUPPLEMENTAL_DYNAMIC_TRANSFER.svg"))
    report = ROOT / "docs/PHASE_SUPPLEMENTAL_DYNAMIC_TRANSFER_20261207.md"
    bind(READOUT_WAVE + "-readout", result, figure, report)
    evidence = base.read(result)
    assert evidence["new_physical_steps"] == evidence["new_solver_calls"] == 0 and evidence["layout_units"] == 3
    summary = summarize(evidence)

    old, old_index = bind("phase-v2740-dynamic-claim-reconciliation-readout",
                          RUNS / "v2740_dynamic_claim_reconciliation/drive/RESULT.json")
    paper_path = str(PAPER.relative_to(ROOT))
    old_sha = old["git_readback"]["files"][paper_path]
    old_commit = old["git_readback"]["commit"]
    archived = subprocess.check_output(["git", "show", f"{old_commit}:{paper_path}"])
    assert hashlib.sha256(archived).hexdigest() == old_sha == old_index[paper_path]
    reference = REFERENCE / "SUMMARY/drive/RESULT.json"
    bind("phase-v2745-supplemental-moving-audit-recovery-summary", reference)
    assert len(base.read(reference)["conditions"]) == 6
    assert all(row["passed"] for row in base.read(reference)["conditions"].values())

    wrappers = load(EXP / READOUT.name / "dispatch.py", "phase_v2750_readout_layouts")
    layouts, slots = {}, []
    for key, (folder, unit) in wrappers.LAYOUTS.items():
        scope = RUNS / folder
        source = scope / "SOURCE_READBACK.json"
        ledger = scope / "SUMMARY/drive/RESULT.json"
        grid = scope / "grid/drive/PUBLIC_STATIC_GRID.json"
        receipt, _ = bind(unit + "-summary", ledger, source, grid, scope / "ASSIGNMENTS.json")
        freeze = base.read(source)
        layouts[key] = {"source_commit": freeze["commit"], "release": receipt["release"], "release_id": receipt["release_id"]}
        arms = evidence["arms"][key]
        assert base.read(ledger)["arms"] == arms
        for sign in ("positive", "negative"):
            phase = arms[f"{sign}-rp-ccr"]["phase"]
            path = ZERO / phase / "TASK.json"
            digest = freeze["files"][str(path.relative_to(ROOT))]
            assert binder.digest(record, path) == digest
            task = base.read(path)
            assert task["actor"]["radius_m"] == .1 and task["actor"]["omega_rad_s"] == .065
            assert task["actor"]["amplitude_m"] == 1.10
            slots.append((LAYOUTS[key], sign, task))
            sources.append(path)

    original = PAPER.read_text()
    revised = update(original, evidence, summary)
    supplement = reproduction(layouts, slots)
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    with FIGURE.open("xb") as stream:
        stream.write(figure.read_bytes())
    with SUPPLEMENT.open("x") as stream:
        stream.write(supplement)
    assert PAPER.read_text() == original
    PAPER.write_text(revised)
    proof = OUT / "drive/RESULT.json"
    proof.parent.mkdir()
    record.save(proof, record.transport.encoded({
        "summary": summary, "layout_archives": layouts, "prior_archived_manuscript_commit": old_commit,
        "prior_archived_manuscript_sha256": old_sha, "updated_manuscript_sha256": binder.digest(record, PAPER),
        "new_physical_steps": 0, "new_solver_calls": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*sources, once, PAPER, FIGURE, SUPPLEMENT])
    for path in (proof, PAPER, FIGURE, SUPPLEMENT):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
