"""Verify the edited manuscript against the actual dynamic result archives."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
WAVE = "phase-v2740-dynamic-claim-reconciliation"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2738-supplemental-dynamic-zero"]).returncode == 0:
        time.sleep(8)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    sources = [HERE / "PROTOCOL.md", HERE / "dispatch.py", PAPER]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert proof["git_readback"]["files"][name] == index[name]
        sources.extend((receipt, *paths))
        return base.read(receipt), index

    comparison = RUNS / "v2735_dynamic_layout_transfer_readout/drive/RESULT.json"
    old_paper, index = bind("phase-v2735-dynamic-layout-transfer-readout-readout", comparison)
    paper_path = str(PAPER.relative_to(ROOT))
    previous_commit = old_paper["git_readback"]["commit"]
    previous = subprocess.check_output(["git", "show", f"{previous_commit}:{paper_path}"])
    prior_sha = old_paper["git_readback"]["files"][paper_path]
    assert hashlib.sha256(previous).hexdigest() == prior_sha == index[paper_path]
    evidence = base.read(comparison)
    north, east = (evidence["counts"][key] for key in ("north", "east"))
    assert north == {"strict_arrival": 1, "safety_refusal": 7, "other_nonarrival": 2, "technical_censor": 0, "unexecuted": 0}
    assert east == {"strict_arrival": 0, "safety_refusal": 7, "other_nonarrival": 3, "technical_censor": 0, "unexecuted": 0}
    assert evidence["paired"]["north"]["east"]["full_only_arrival"] and evidence["overall_superiority_supported"] is False
    mechanism = evidence["east_mechanism"]
    assert mechanism["positive"]["tapes_identical"] and mechanism["negative"]["first_realized_control_difference_native"] == 3881
    witness = mechanism["negative"]["matched_admission_witness"]
    assert witness["native"] == 3880 and witness["candidate_motion_native"] == 5 and witness["admitted"] == [True, False]
    assert witness["actor_lower_m"][0] >= .24353421020226934 > witness["actor_lower_m"][1]
    rpp = RUNS / "v2734_east_dynamic_paired_transfer/negative-rpp/drive"
    bind("phase-v2734-east-dynamic-paired-transfer-negative-rpp", rpp / "RESULT.json", rpp / "NATIVE_REPLIES.jsonl")
    terminal = base.read(rpp / "RESULT.json")
    final_reply = json.loads((rpp / "NATIVE_REPLIES.jsonl").read_text().splitlines()[-1])["response"]
    assert final_reply["command"][0] < 0. and final_reply["wrapper_or_native_return"] == "RPP_COMMAND_OUTSIDE_DECLARED_FORWARD_DOMAIN"
    assert math.isclose(terminal["terminal_distance_m"], .5696272255017664, abs_tol=1e-12)
    screen = RUNS / "v2736_east_saved_postbrake_screen/drive/RESULT.json"
    bind("phase-v2736-east-saved-postbrake-screen-readout", screen)
    diagnostic = base.read(screen)
    assert diagnostic["new_physical_steps"] == diagnostic["new_proposal_calls"] == 0
    for row in diagnostic["pairs"].values():
        assert row["status"] == "screened"
        assert all(not arm["certified_positive_durations"] for arm in row["refusal_and_stop"]["after_stop"]["arms"].values())
    text = PAPER.read_text()
    for phrase in ("one observed arrival benefit", "3,880", "0.570 m", "0.005 m progress criterion", "Overall superiority remains unresolved"):
        assert phrase in text, phrase
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({
        "prior_manuscript_sha256": prior_sha, "prior_manuscript_git": previous_commit,
        "updated_manuscript_sha256": binder.digest(record, PAPER), "counts": evidence["counts"],
        "east_mechanism_witness": witness, "east_rpp_terminal_distance_m": terminal["terminal_distance_m"],
        "post_stop_fixed_proposal_positive_admissions": 0, "overall_superiority_supported": False,
        "new_physical_steps": 0, "new_proposal_calls": 0,
    }))
    receipt = helper.publish(base, "readout", OUT, [*sources, once])
    for path in (result, PAPER):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
