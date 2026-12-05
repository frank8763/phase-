"""Report the measured A-route outcomes and the native common prefix."""
import gzip
import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
PARENT = RUNS / "v2357_crossing_a_paired_commitment"
OUT = RUNS / "v2358_crossing_a_pair_readout"
DOC = ROOT / "docs/V2357_CROSSING_A_PAIRED_COMMITMENT_20261206.md"
ARMS = ("SHORT", "LONG")
FIELDS = ("qpos", "qvel", "ctrl", "mocap_pos", "mocap_quat", "time")


def read(path):
    return json.loads(path.read_text())


def first_scan(scope):
    with gzip.open(scope / "vehicle/SENSORS.json.gz", "rt") as stream:
        return json.load(stream)[0]


def compare(short, long):
    result = {"same_actual_first_scan": first_scan(short) == first_scan(long),
              "same_model": read(short / "vehicle/SETUP.json")["model_sha256"] == read(long / "vehicle/SETUP.json")["model_sha256"]}
    with np.load(short / "vehicle/INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        long / "vehicle/INITIAL_STATE.npz", allow_pickle=False,
    ) as b:
        result["same_full_initial_state"] = np.array_equal(a["state"], b["state"])
    assert all(result.values()), result
    with np.load(short / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        long / "vehicle/NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        common_span = min(len(a["time"]), len(b["time"]))
        comparisons = []
        for key in FIELDS:
            x, y = a[key][:common_span], b[key][:common_span]
            comparisons.append(np.equal(x, y).reshape(common_span, -1).all(axis=1))
        mismatch = np.flatnonzero(~np.logical_and.reduce(comparisons))
        result["exact_common_native_prefix"] = int(mismatch[0]) if len(mismatch) else common_span
    a, b = [read(scope / "vehicle/BODY_COMMANDS.json") for scope in (short, long)]
    result["first_distinct_command_native"] = next((i for i, (x, y) in enumerate(zip(a, b)) if x[1:] != y[1:]), None)
    result["compared_overlap_native"] = common_span
    return result


def main():
    assert os.sched_getaffinity(0) == {4}
    assignment = read(PARENT / "ASSIGNMENTS.json")
    words = {"arrival": "到达", "safety_refusal": "安全拒绝", "other_nonarrival": "其他未到达",
             "technical_censor": "技术删失", "unexecuted": "未执行"}
    reference = read(RUNS / "v2356_crossing_a_visible_reference/visible_crossing_A/REFERENCE/drive/RESULT.json")
    scopes, entries = {}, {}
    for name in ARMS:
        scope = PARENT / "visible_crossing_A" / name / "drive"
        outcome = assignment[name]
        tag = RUNS / f"phase-v2357-crossing-a-pair-{name.lower()}-20261206-transport/REMOTE_CLOSURE.json"
        entry = {"classification": outcome, "remote": read(tag)["release"] if tag.is_file() else None}
        for file, key in (("RESULT.json", "result"), ("FAILURE.json", "failure"), ("TRAJECTORY_AUDIT.json", "audit")):
            if (scope / file).is_file():
                entry[key] = read(scope / file)
        if outcome in {"arrival", "safety_refusal", "other_nonarrival"}:
            assert entry["remote"] and entry["audit"]["passed"] and read(scope / "REPLAY.json")["passed"]
            scopes[name] = scope
        if (scope / "LONG_ATTEMPTS.jsonl").is_file():
            entry["long_attempts"] = [json.loads(line) for line in (scope / "LONG_ATTEMPTS.jsonl").read_text().splitlines()]
        entries[name] = entry
    comparison = compare(*[scopes[arm] for arm in ARMS]) if len(scopes) == 2 else None
    result = {"formal_tasks": 0, "reference": reference, "candidate_arms": entries, "paired_evidence": comparison}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    report = ["# A 可见起点的长短承诺前瞻对照", "",
              f"物理参考到达，停稳终距 {reference['goal_distance_m']:.6f} m。候选协议要求从重置运行并只用实测历史控制。",
              "", "| 方法 | 分类 | 实际步 | 完整停车步 | 末距 m | 最低实际净空 m | 归档 |",
              "| --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for name in ARMS:
        entry = entries[name]
        row = entry.get("result", entry.get("failure", {}))
        distance = row.get("goal_distance_m")
        minimum = row.get("minimum_actual_clearance_m")
        gap = "—" if distance is None else f"{distance:.6f}"
        clear = "—" if minimum is None else f"{minimum:.6f}"
        link = f"[实际回读]({entry['remote']})" if entry["remote"] else "—"
        report.append(f"| {name} | {words[entry['classification']]} | {row.get('actual_native', '—')} | "
                      f"{row.get('stop_native', '—')} | {gap} | {clear} | {link} |")
    report.append("")
    if comparison:
        report.append(f"模型、完整初态和实际首帧一致。数字轨迹的共同前缀为 {comparison['exact_common_native_prefix']:,} 个原生步。")
        first = comparison["first_distinct_command_native"]
        if first is None:
            report.append("两条实录的共同覆盖区间内控制请求完全一致。")
        else:
            report.append(f"第 {first:,} 个原生步首次出现控制请求差异。")
    attempts = entries["LONG"].get("long_attempts", [])
    report.extend(["", f"长臂完整长动作候选共 {len(attempts)} 个，认证成功 {sum(item['admitted'] for item in attempts)} 个。",
                   "", "这是调整起点后的 A 场景开发对照，原正式任务分母保持。"])
    with DOC.open("x") as stream:
        stream.write("\n".join(report)+"\n")


if __name__ == "__main__":
    main()
