"""Verify the intermediate commitment cohort and extend the paper."""
from collections import Counter
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
ORIGINAL = RUNS / "v2719_north_mid_commitment"
ORIGINAL_WAVE = "phase-v2719-north-mid-commitment"
PARENT = RUNS / "v2722_north_mid_transport_resume"
PARENT_WAVE = "phase-v2722-north-mid-transport-resume"
WAVE = "phase-v2723-north-commitment-continuation-paper"
EARLIER = RUNS / "v2717_north_shorter_claim_readout/drive/RESULT.json"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
REPORT = ROOT / "docs/PHASE_NORTH_COMMITMENT_SENSITIVITY_20261207.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_report(cohorts, arms, paired, classification, archive):
    readout = load(EXP / "v2713_north_paired_claim_readout/dispatch.py")
    title = "# North dynamic commitment sensitivity"
    header = "| Anchor | Commitment maximum | Assigned | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |"
    rows = [header, "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for anchor, cap, count in cohorts:
        statuses = [count[key] for key in readout.LABELS]
        rows.append(f"| {anchor} | {cap:,} | {sum(statuses)} | " + " | ".join(map(str, statuses)) + " |")
    report = [
        title, "",
        "The caps are repeated development settings on one north layout with two obstacle phases. "
        "The later-stop wave has its own start state. All natural-reset rows recreate the corresponding "
        "2,200-step stationary tape and use the same route and registered candidate interfaces.", "",
        *rows, "",
        "## 2,100-step maximum by method and phase", "", *readout.table(arms), "",
    ]
    for phase, row in paired.items():
        if row["four_method_comparison_complete"]:
            full = "reached the goal" if row["rpccr_arrival"] else "ended short of the strict goal"
            report.append(f"In the {phase} phase, full RP-CCR {full}. "
                          f"{row['baselines_arrived']} of the three baseline arms reached the strict goal.")
        else:
            report.append(f"The {phase} phase has an incomplete set of auditable baseline comparisons.")
        if row["mechanism_comparison_complete"]:
            report.append(f"The full versus axis-only contrast changed terminal distance by "
                          f"{row['distance_reduction_m']:+.3f} m of reduction, with a strict-arrival "
                          f"difference of {row['arrival_effect']:+d}.")
        else:
            report.append(f"The {phase} phase has an incomplete auditable history ablation.")
        report.append("")
    report.extend(("This sensitivity study estimates the outcomes of the declared systems in these phases. "
                   "The evidence leaves general superiority unresolved.", "",
                   f"[Verified intermediate cohort]({archive})", "",
                   "[Verified earlier cohorts and ablation results](PHASE_NORTH_DYNAMIC_SHORTER_PAIRED_CLAIMS_20261206.md)",
                   ""))
    with REPORT.open("x") as stream:
        stream.write("\n".join(report))

    scope = (f"The registered intermediate wave used a 2,100-step maximum. Its ten slots yielded "
             f"{classification['strict_arrival']} strict arrivals, {classification['safety_refusal']} safety refusals, "
             f"{classification['other_nonarrival']} bounded nonarrivals, "
             f"{classification['technical_censor']} technical censors and {classification['unexecuted']} unexecuted slots. "
             "All outcomes remain in the denominator for this setting. "
             "The 800, 2,100 and 3,400-step caps are development settings on the same layout. "
             "[Commitment sensitivity and per-phase evidence](../../PHASE_NORTH_COMMITMENT_SENSITIVITY_20261207.md)\n\n")
    text = PAPER.read_text()
    marker = "## 7. Discussion"
    assert text.count(marker) == 1 and REPORT.name not in text
    PAPER.write_text(text.replace(marker, scope + marker))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode == 0:
        time.sleep(10)
    readout = load(EXP / "v2713_north_paired_claim_readout/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    readout.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    record = base.record
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(PARENT_WAVE + "-summary")
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    bound = binder.bound_git(base, summary, receipt)
    index = indexer.indexed_members(base, receipt, token)
    relative = str(summary.relative_to(ROOT))
    assert index[relative] == bound["git_readback"]["files"][relative]
    terminal = base.read(summary)
    assert terminal["motion_block_cap"] == 2100 and terminal["anchor"] == "natural_reset_2200"
    arms = terminal["arms"]
    assert set(arms) == {f"{phase}-{method}" for phase in readout.PHASES for method in readout.METHODS}
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [HERE / name for name in ("PROTOCOL.md", "dispatch.py")]
    source.extend((once, summary, receipt, ORIGINAL / "ASSIGNMENTS.json", ORIGINAL / "QUEUE_EXIT",
                   ORIGINAL / "OWNED_CHILD", PARENT / "QUEUE_EXIT", PARENT / "OWNED_CHILD"))
    for slot, row in arms.items():
        if row["classification"] == "unexecuted":
            continue
        evidence_wave = row["evidence_wave"]
        assert evidence_wave in (ORIGINAL_WAVE, PARENT_WAVE)
        arm_receipt = helper.receipt(f"{evidence_wave}-{slot}")
        drive = (ORIGINAL if evidence_wave == ORIGINAL_WAVE else PARENT) / slot / "drive"
        if "release_id" in row:
            proof = binder.bound_git(base, drive / "RESULT.json", arm_receipt)
            assert row == {**base.read(drive / "RESULT.json"), "release_id": proof["release_id"],
                           "evidence_wave": evidence_wave}
            for name in readout.AUDITED:
                path = drive / name
                binder.bound_git(base, path, arm_receipt)
                assert base.read(path)["passed"]
        else:
            assert row["classification"] == "technical_censor"
            binder.bound_git(base, drive / "FAILURE.json", arm_receipt)
        source.append(arm_receipt)

    earlier_receipt = helper.receipt("phase-v2717-north-shorter-claim-readout-readout")
    binder.bound_git(base, EARLIER, earlier_receipt)
    source.extend((EARLIER, earlier_receipt))
    earlier = base.read(EARLIER)["comparisons"]
    counts = Counter(row["classification"] for row in arms.values())
    classification = {key: counts[key] for key in readout.LABELS}
    cohorts = [
        ("Later measured stop", 3400, earlier["Later measured stop"]["counts"]),
        ("Natural reset stop", 3400, earlier["Natural reset stop"]["counts"]),
        ("Natural reset stop", 800, earlier["Natural reset, 800-step maximum"]["counts"]),
        ("Natural reset stop", 2100, classification),
    ]
    paired = {phase: readout.evaluate(arms, phase) for phase in readout.PHASES}
    write_report(cohorts, arms, paired, classification, bound["release"])
    drive = OUT / "drive"
    drive.mkdir()
    result = drive / "RESULT.json"
    record.save(result, record.transport.encoded({
        "cohorts": cohorts, "arms": arms, "paired": paired,
        "new_formal_assignments": 0, "overall_superiority_supported": False,
    }))
    archived = helper.publish(base, "readout", OUT, [*source, REPORT, PAPER])
    for path in (result, REPORT, PAPER):
        binder.bound_git(base, path, archived)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
