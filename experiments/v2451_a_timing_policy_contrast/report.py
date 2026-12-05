"""Bind the measured decision events and outcomes of the two A1 perturbations."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2451_a_timing_policy_contrast"
PARENT = RUNS / "v2450_a_bounded_causal_timing_transfer"
WAVE = "phase-v2451-a-timing-policy-contrast"
PARENT_WAVE = "phase-v2450-a-bounded-causal-timing-transfer"
PAPER = ROOT / "docs/PHASE_A_BOUNDED_CAUSAL_TIMING_TRANSFER_20261206.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2700
    while not (PARENT / "QUEUE_EXIT").is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT_WAVE]).returncode == 0
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase A1 measured prospective two-checkpoint timing and unchanged prior scope."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources = [HERE / "report.py", once]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        sources.extend((path, receipt))

    assignments = PARENT / "ASSIGNMENTS.json"
    bind(assignments, PARENT_WAVE+"-summary")
    rows = base.read(assignments)
    earlier = RUNS / "v2449_phase_transfer_timing_report/drive/RESULT.json"
    bind(earlier, "phase-v2449-phase-transfer-timing-report-summary")
    previous = base.read(earlier)
    decisions = {}
    for arm in ("active", "stationary"):
        state = rows[arm]
        if state["classification"] in ("unexecuted", "technical_censor"):
            continue
        drive = PARENT / arm / "visible_crossing_A/NAVIGATE/drive"
        tag = PARENT_WAVE+f"-{arm}-physical"
        terminal = drive / "RESULT.json"
        bind(terminal, tag)
        assert base.read(terminal)["stop_native"] == 2200
        for name in ("REPLAY", "INDEPENDENT_AUDIT", "TRAJECTORY_AUDIT", "PAIR_ENTRY_AUDIT"):
            proof = drive / f"{name}.json"
            bind(proof, tag)
            assert base.read(proof)["passed"]
        log = drive / "ACTIVE_OBSERVATION.jsonl"
        bind(log, tag)
        events = [json.loads(line) for line in log.read_text().splitlines()]
        final = [r for r in events if r["action"] == "FINISH"]
        decisions[arm] = [{"native": event["native"], "admitted": event["used"],
                          "actor_bound_m": event["certificate"]["actor_m"] if event["certificate"] else None}
                          for event in final]
    with PAPER.open("x") as stream:
        print("# Bounded causal decision timing on the new A1 perturbation\n", file=stream)
        print("The +1 s phase and seed 10060106 were registered before the first packet. "
              "The route, observation contrast, 3,400-step long action and complete 2,200-step stop are common. "
              "Both arms consider native 3,750 and 4,000 in that order, using the first admissible live certificate.\n",
              file=stream)
        print("| Observation | Actor bound at 37.5 s (m) | Actor bound at 40.0 s (m) | Outcome | "
              "Actual steps | Terminal distance (m) |", "| --- | ---: | ---: | --- | ---: | ---: |",
              sep="\n", file=stream)
        for arm in ("stationary", "active"):
            def sampled(tick):
                value = next((n["actor_bound_m"] for n in decisions.get(arm, []) if n["native"] == tick), None)
                return "—" if value is None else f"{value:.6f}"
            row = rows[arm]
            distance = f"{row['terminal_distance_m']:.3f}" if "terminal_distance_m" in row else "—"
            print(f"| {arm} | {sampled(3750)} | {sampled(4000)} | "
                  f"{row['classification'].replace('_', ' ')} | {row.get('physical_native', '—')} | {distance} |",
                  file=stream)
        print("\nThe unchanged prediction threshold was 0.243534 m. Earlier +2 s development runs and "
              "their original refusals are reported separately. The current experiment varies phase and seed "
              "jointly and tests the prescribed decision rule on one new condition. "
              "[Earlier timing report](PHASE_A_PHASE_NOISE_TIMING_20261206.md)", file=stream)
        print("\nFormal task counts are unchanged.", file=stream)
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "new_condition": rows, "live_causal_decisions": decisions, "previous_conditions": {
            "original": previous["original"], "earlier": previous["earlier"]},
        "new_physical_steps": 0, "new_formal_tasks": 0,
    }))
    helper.publish(base, "summary", OUT, [*sources, PAPER])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
