"""Check whether each realized B refresh effect had an exact pre-refresh prefix."""
from datetime import datetime, timezone
import gzip
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2483-b-refresh-prefix-exactness"
ORIGINAL = RUNS / "v2475_b_native_feedback_live"
NEW = RUNS / "v2481_b_one_refresh_feedback"
REPORT = RUNS / "v2482_b_one_refresh_paper_report"
METHODS = ("dwa", "mppi")
CASE = "minus30/visible_crossing_B"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def scan(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def compare(base, early, late, refresh):
    lr, rr = (base.read(d / "vehicle/BODY_COMMANDS.json") for d in (early, late))
    before = min(len(lr), len(rr))
    change = next((i for i, (l, r) in enumerate(zip(lr, rr)) if l[1:] != r[1:]), None)
    common = before if change is None else change
    assert common >= 3045
    with np.load(early / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as left, np.load(
        late / "vehicle/NATIVE_TRACE.npz", allow_pickle=False
    ) as right:
        assert left.files == right.files
        assert all(np.array_equal(left[k][:common], right[k][:common]) for k in left.files)
    for name, count in (("SENSORS", common//5+1), ("CONTACTS", common+1)):
        a, b = (scan(d / "vehicle" / f"{name}.json.gz") for d in (early, late))
        assert a[:count] == b[:count]
    return {"original_and_updated_exact_measured_prefix_native": common,
            "first_different_physical_request_native": change, "live_refresh_native": refresh,
            "same_prefix_through_refresh": refresh is not None and common >= refresh}


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    end = time.monotonic() + 2600
    while not (REPORT / "QUEUE_EXIT").exists():
        assert time.monotonic() < end
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "phase-v2482-b-one-refresh-paper-report"]).returncode == 0
        time.sleep(8)
    assert (REPORT / "QUEUE_EXIT").read_text().strip() == "0"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [once, HERE / "report.py"]
    report = REPORT / "drive/RESULT.json"
    receipt = helper.receipt("phase-v2482-b-one-refresh-paper-report-readout")
    binder.bound_git(base, report, receipt)
    sources.extend((report, receipt))
    data = base.read(report)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    result = {}
    for method in METHODS:
        live = data["live_refresh"][method]
        if live["classification"] in ("technical_censor", "unexecuted"):
            result[method] = {"tested": False, "classification": live["classification"]}
            continue
        entry = live["causal_updates"]
        refresh = entry[0]["native"] if entry else None
        for scope, label in ((ORIGINAL, "phase-v2475-b-native-feedback-live"),
                             (NEW, "phase-v2481-b-one-refresh-feedback")):
            receipt = helper.receipt(f"{label}-{method}-physical")
            sources.append(receipt)
            index = indexer.indexed_members(base, receipt, token)
            path = scope / CASE / method / "drive" / "vehicle"
            for name in ("NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz"):
                f = path / name
                key = str(f.relative_to(ROOT))
                assert binder.digest(record, f) == index[key], key
        early, late = (d / CASE / method / "drive" for d in (ORIGINAL, NEW))
        result[method] = {"tested": True, **compare(base, early, late, refresh)}
    (OUT / "drive").mkdir()
    record.save(OUT / "drive/RESULT.json", record.transport.encoded({
        "passed": True, "new_physical_steps": 0, "new_formal_tasks": 0, "arms": result,
    }))
    helper.publish(base, "readout", OUT, sources)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
