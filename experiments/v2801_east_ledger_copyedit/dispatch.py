"""Copyedit the east denominator sentence against its verified source ledger."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2801-east-ledger-copyedit"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    prior = load(EXP / "v2800_east_refreshed_paper_radius/dispatch.py")
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(prior.OUT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(prior.WAVE + "-readout")
    ledger = prior.OUT / "drive/RESULT.json"
    artifacts = [prior.PAPER, prior.FIGURE, prior.INVENTORY]
    verify(base, indexer, token, receipt, [ledger, *artifacts])
    counts = base.read(ledger)["counts"]
    assert counts == {"strict_arrival": 1, "safety_refusal": 3, "other_nonarrival": 1, "technical_censor": 0, "unexecuted": 0}
    original = prior.PAPER.read_text()
    old = "The five conditional slots yielded 1 strict arrivals, 3 safety refusals, 1 bounded nonarrivals, 0 technical censors and 0 unexecuted assignments."
    new = ("The five conditional slots yielded one strict arrival, three safety refusals and one bounded nonarrival. "
           "There were zero technical censors and zero unexecuted assignments.")
    assert original.count(old) == 1
    once = OUT / "QUEUE.once"
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner = OUT / "OWNED_CHILD"
    owner.touch(exist_ok=False)
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir()
    revised = OUT / "MANUSCRIPT.next"
    record.save(revised, original.replace(old, new, 1).encode())
    assert prior.PAPER.read_text() == original
    revised.replace(prior.PAPER)
    record.save(result, record.transport.encoded({"counts": counts, "new_vehicle_steps": 0,
        "prior_paper_commit": base.read(receipt)["git_readback"]["commit"]}))
    closure = helper.publish(base, "readout", OUT, [once, owner, receipt, ledger, *artifacts,
                                                     HERE / "PROTOCOL.md", HERE / "dispatch.py"])
    verify(base, indexer, token, closure, [result, *artifacts])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
