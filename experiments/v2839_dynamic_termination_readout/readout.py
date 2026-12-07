"""Check the saved final replies in the six-layout dynamic comparison."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
REPORT = ROOT / "docs/paper_ras/working_20261126/DYNAMIC_TERMINATION_EVIDENCE_20261207.md"


def load(path):
    spec = spec_from_file_location(path.parent.name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")


def ledgers(source):
    verified = source.summarize()
    assert verified == source.read(source.OUT / "drive/RESULT.json")["layouts"]
    return {layout: source.read(RUNS / scope / "RESULT.json")["arms"]
            for layout, (scope, _, _) in source.SCOPES.items()}


def bind(source, rows):
    assert os.sched_getaffinity(0) == {5}
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    load(EXP / "v2833_staggered_terminal_unused_screen/git_transport.py").read_small_assets(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"], timeout=10).stdout.decode().strip()
    wanted = {arm["release_id"]: (layout, slot) for layout, arms in rows.items() for slot, arm in arms.items()
              if arm["classification"] == "other_nonarrival"}
    assert len(wanted) == 12
    receipts = {}
    for path in RUNS.glob("phase-*-20261206-transport/REMOTE_CLOSURE.json"):
        release_id = source.read(path)["release_id"]
        if release_id in wanted:
            assert release_id not in receipts
            receipts[release_id] = path
    assert receipts.keys() == wanted.keys()

    def check(release_id):
        path = receipts[release_id]
        proof = source.read(path)
        names = proof["git_readback"]["files"]
        layout, slot = wanted[release_id]
        native, = [name for name in names if name.endswith(f"/{slot}/drive/NATIVE_REPLIES.jsonl")]
        files = [native, str(Path(native).with_name("DECISIONS.jsonl")),
                 str(Path(native).with_name("TRAJECTORY_AUDIT.json"))]
        index = indexer.indexed_members(base, path, token)
        checked = {}
        for name in files:
            digest = sha256((ROOT / name).read_bytes()).hexdigest()
            assert digest == index[name] == names[name], name
            checked[name] = digest
        return {"layout": layout, "slot": slot, "release_id": release_id, "release": proof["release"],
                "commit": proof["git_readback"]["commit"], "native": native, "files": checked}

    with ThreadPoolExecutor(max_workers=3) as pool:
        bound = list(pool.map(check, wanted))
    OUT.mkdir(exist_ok=False)
    write(OUT / "INPUT_READBACK.json", bound)


def response_class(response):
    command = response.get("command")
    if response["status"] != 0:
        return "native_nonzero_status"
    if command is None or len(command) != 2 or not all(map(math.isfinite, command)):
        return "invalid_command"
    speed, yaw = command
    if speed == yaw == 0:
        return "zero_command"
    if speed < 0:
        return "reverse_command"
    if .005 <= speed <= .10000001 and abs(yaw) <= speed / 1.32 + 1e-8:
        return "forward_domain"
    return "other_outside_domain"


def summarize(source, rows):
    assert os.sched_getaffinity(0) == {6}
    terminations = Counter((arm["classification"], arm["termination"]) for arms in rows.values() for arm in arms.values())
    assert sum(terminations.values()) == 60
    assert all(arm["causal_wait_blocks"] == 0 for arms in rows.values() for arm in arms.values())
    reviewed = []
    for binding in source.read(OUT / "INPUT_READBACK.json"):
        for name, digest in binding["files"].items():
            assert sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        arm = rows[binding["layout"]][binding["slot"]]
        assert arm["classification"] == "other_nonarrival" and arm["termination"] == "no_forward_progress_reply"
        path = ROOT / binding["native"]
        audit = source.read(path.with_name("TRAJECTORY_AUDIT.json"))
        assert audit["passed"] and audit["complete_stop_native"] == 2200 and audit["matched_prefix_native"] == 2200
        native = [json.loads(line) for line in path.read_bytes().splitlines()]
        decisions = [json.loads(line) for line in path.with_name("DECISIONS.jsonl").read_bytes().splitlines()]
        tick = native[-1]["native"]
        replies = [row for row in native if row["native"] == tick]
        assert tick == arm["physical_steps"] - 2200 and len(native) == arm["solver_calls"]
        assert [row["attempt"] for row in replies] == list(range(12 if binding["slot"].endswith("mppi") else 1))
        assert decisions[-1]["kind"] == "terminal" and decisions[-1]["termination"] == "no_forward_progress_reply"
        final = [row for row in decisions if row.get("native") == tick]
        assert len(final) == 1 and final[0]["kind"] == "hold" and final[0]["proof"]["admitted"]
        kinds = {response_class(row["response"]) for row in replies}
        assert len(kinds) == 1 and kinds <= {"zero_command", "reverse_command", "native_nonzero_status"}
        reviewed.append({**binding, "last_decision_native": tick, "terminal_replies": len(replies),
                         "terminal_reply_class": kinds.pop(), "terminal_candidate_certificates": 0,
                         "first_terminal_response": {key: replies[0]["response"].get(key) for key in ("status", "command")}})
    counts = Counter(row["terminal_reply_class"] for row in reviewed)
    assert counts == {"zero_command": 9, "reverse_command": 2, "native_nonzero_status": 1}
    assert sum(row["terminal_replies"] for row in reviewed) == 89
    assert [terminations["safety_refusal", reason] for reason in ("standalone_brake_refused", "no_admitted_rpccr_profile",
             "no_admitted_native_progress")] == [8, 14, 15]
    result = {"registered_arms": 60, "no_causal_waits": 60, "reviewed_nonarrivals": reviewed,
              "terminal_reply_arm_counts": counts, "closure_reasons": [
                  {"classification": outcome, "termination": reason, "count": count}
                  for (outcome, reason), count in sorted(terminations.items())],
              "new_vehicle_steps": 0, "new_native_queries": 0, "new_physical_replay_steps": 0,
              "new_formal_assignments": 0}
    (OUT / "drive").mkdir()
    write(OUT / "drive/RESULT.json", result)
    table = ["# Terminal decisions in the six dynamic development layouts", "",
             "The sixty archived assignments retain eleven strict stopped arrivals, thirty-seven safety refusals and twelve "
             "bounded nonarrivals. Eight safety refusals ended at a rejected standalone brake check, fourteen recorded a progress-bearing "
             "RP-CCR profile that failed admission and fifteen recorded a progress-bearing baseline candidate that failed admission.", "",
             "Each of the twelve bounded nonarrivals passed its final brake check. At that decision, nine arms returned zero "
             "commands (seven MPPI and two DWA), two returned a reverse command (one RPP and one DWA), and one RPP arm returned "
             "native status −3 without a command. None generated a motion candidate certificate at the terminal decision. The twelve "
             "runs had 89 terminal replies in total and kept their original bounded-nonarrival outcomes. Earlier proposals can "
             "have different outcomes. The terminal replies describe the declared adaptations within the shared forward domain.", "",
             "| Layout | Arm | Terminal decision step | Replies | Terminal response |", "|---|---|---:|---:|---|"]
    labels = {"zero_command": "Zero command", "reverse_command": "Reverse command", "native_nonzero_status": "Native status −3"}
    for row in reviewed:
        text = labels[row["terminal_reply_class"]]
        table.append(f"| {row['layout']} | {row['slot']} | {row['last_decision_native']:,} | {row['terminal_replies']} | {text} |")
    table.extend(("", "The local reply, decision and trajectory audit bytes were compared with the frozen Git digests and twelve "
                  "independent Release indexes. The readout used the recorded decisions and added zero native queries, vehicle steps "
                  "or physical replay. [Six-layout method dispositions](DYNAMIC_METHOD_DISPOSITIONS_20261207.md)", ""))
    with REPORT.open("x") as stream:
        stream.write("\n".join(table))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("bind", "summarize"))
    args = parser.parse_args()
    source = load(EXP / "v2830_dynamic_comparison_paper/readout.py")
    stage = bind if args.stage == "bind" else summarize
    stage(source, ledgers(source))
