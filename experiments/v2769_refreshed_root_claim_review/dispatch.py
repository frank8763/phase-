"""Archive the limited terminal-domain interpretation of the comparison."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2769-refreshed-root-claim-review"
WORKING = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORKING / "MANUSCRIPT.md"
INVENTORY = WORKING / "REFRESHED_ROOT_REPRODUCIBILITY_20261207.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def motion_replies(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream]


def substitute(contents, original, replacement):
    assert contents.count(original) == 1, original
    return contents.replace(original, replacement, 1)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end = time.monotonic() + 900
    child = "phase-v2768-refreshed-rpp-terminal-bank"
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", child]).returncode == 0:
        assert time.monotonic() < end
        time.sleep(8)
    assert (RUNS / "v2768_refreshed_rpp_terminal_bank/QUEUE_EXIT").read_text().strip() == "0"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py")]

    def bind(tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name], name
        sources.extend((receipt, *paths))
        return base.read(receipt)

    prior = bind("phase-v2767-refreshed-north-paper-readout-readout", PAPER, INVENTORY,
                 WORKING / "figures/north_offset_refreshed_root.svg")
    original, inventory = PAPER.read_text(), INVENTORY.read_text()
    scope = RUNS / "v2766_refreshed_north_five_arm"
    ledger = scope / "SUMMARY/drive/RESULT.json"
    baseline_tag = "phase-v2766-refreshed-north-five-arm"
    bind(baseline_tag + "-summary", ledger)
    a = base.read(ledger)["arms"]
    assert [(label, a[label]["classification"]) for label in ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")] == [
        ("rp-ccr", "strict_arrival"), ("rp-ccr-axis", "safety_refusal"), ("rpp", "other_nonarrival"),
        ("dwa", "safety_refusal"), ("mppi", "other_nonarrival")]
    rpp, mppi = [scope / label / "drive/NATIVE_REPLIES.jsonl" for label in ("rpp", "mppi")]
    bind(baseline_tag + "-rpp", rpp)
    bind(baseline_tag + "-mppi", mppi)
    rpp_end = motion_replies(rpp)[-1]
    zeros = [row for row in motion_replies(mppi) if row["native"] == 8460]
    assert rpp_end["native"] == 14600 and rpp_end["response"]["command"][0] == -.05
    assert len(zeros) == 12 and all(row["response"]["status"] == 0 and row["response"]["command"] == [0., 0.] for row in zeros)
    result = RUNS / "v2768_refreshed_rpp_terminal_bank/drive/RESULT.json"
    note = WORKING / "REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md"
    diagnosis = bind(child + "-readout", result, note)
    examined = [candidate for root in base.read(result)["screened"] for candidate in root["candidates"]]
    assert len(examined) == 21 and not any(row["eligible"] and row["predicted_pose_goal"] for row in examined)
    closest = min((row for row in examined if row["eligible"]), key=lambda row: row["distance_m"])
    assert closest["distance_m"] <= .45 and closest["heading_error_rad"] > .15

    polished = substitute(original,
        "The five development slots yielded 1 strict arrivals, 2 safety refusals, 2 bounded nonarrivals, 0 technical censors and 0 unexecuted slots.",
        "Full RP-CCR was the only strict arrival in this five-arm development comparison. Two arms safely refused and two stopped without arrival under the registered bounds. All five slots have audited terminal outcomes.")
    polished = substitute(polished,
        "Nominal movement-step differences are measured in simulation.",
        "The refresh jointly advances actor time and updates the observation history. Motion-step counts measure simulated plant time.")
    figure_start = "![Measured distance and clearance after the refreshed common root]"
    polished = substitute(polished, figure_start,
        "RPP's final native reply requested reverse motion at 0.05 m/s, outside the disclosed forward domain. "
        "At the three recorded approach roots, none of the 21 predictions using the registered duration bank met both pose gates. "
        f"The closest eligible prediction reached {closest['distance_m']:.3f} m with a {closest['heading_error_rad']:.3f} rad heading error. "
        "MPPI returned twelve zero commands at its second continuation root. These terminations preserve the observed behavior "
        "of the registered native interfaces. [RPP terminal commitment evidence](REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md)\n\n" + figure_start)
    corrected_inventory = inventory + ("\nThe [RPP terminal commitment evidence](REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md) "
                                      f"binds the original native reverse reply and the saved forward duration bank. "
                                      f"[Verified terminal diagnostics]({diagnosis['release']})\n")
    once = OUT / "QUEUE.once"
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    proof = OUT / "drive/RESULT.json"
    proof.parent.mkdir()
    record.save(proof, record.transport.encoded({"prior_commit": prior["git_readback"]["commit"], "rpp_predictions": 21,
                                                "closest_rpp": closest, "new_physical_steps": 0, "new_solver_queries": 0}))
    assert PAPER.read_text() == original and INVENTORY.read_text() == inventory
    for document, content in ((PAPER, polished), (INVENTORY, corrected_inventory)):
        staged = OUT / document.name
        record.save(staged, content.encode())
        staged.replace(document)
    paths = sorted({*sources, once, proof, PAPER, INVENTORY})
    tag = WAVE + "-readout"

    def release_api(route, *, value=None):
        if route == f"{record.API}/releases" and value is not None:
            value["body"] = "Manuscript clarification of the verified forward-domain continuation and the RPP terminal diagnostic."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(paths, "Qualify the refreshed-root comparison against the verified baseline outcomes")
        record.transport.api = release_api
        try:
            record.archive(OUT, tag + "-20261206", extra=paths)
        finally:
            record.transport.api = base.transport_api
    bind(tag, proof, PAPER, INVENTORY)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
