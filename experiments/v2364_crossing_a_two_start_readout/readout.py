"""Compare the two complete paired A experiments without pooling their roots."""
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2364_crossing_a_two_start_readout"
DOC = ROOT / "docs/PHASE_A_VISIBLE_START_COMPARISON_20261206.md"
spec = importlib.util.spec_from_file_location("phase_v2364_pair_compare",
    ROOT / "experiments/v2358_crossing_a_pair_readout/readout.py")
pair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pair)
RUNS = ROOT / "runs"
CONDITIONS = (
    ("第一固定起点", "v2356_crossing_a_visible_reference", "v2357_crossing_a_paired_commitment", "v2357-crossing-a-pair"),
    ("第二固定起点", "v2362_crossing_a_second_visible_reference", "v2363_crossing_a_second_paired_commitment", "v2363-second-a-pair"),
)
CLASS = {"arrival": "到达", "safety_refusal": "安全拒绝", "other_nonarrival": "其他未到达",
         "technical_censor": "技术删失", "unexecuted": "未执行"}


def one_case(reference, root, tag):
    ref = RUNS / reference
    task = pair.read(ref / "TASKS.json")["tasks"]["visible_crossing_A"]
    outcome = pair.read(ref / "visible_crossing_A/REFERENCE/drive/RESULT.json")
    assert outcome["development_pose_arrival"]
    root = RUNS / root
    assigned = pair.read(root / "ASSIGNMENTS.json")
    rows, scopes = {}, []
    for arm in ("SHORT", "LONG"):
        scope = root / "visible_crossing_A" / arm / "drive"
        receipt = RUNS / f"phase-{tag}-{arm.lower()}-20261206-transport/REMOTE_CLOSURE.json"
        row = {"classification": assigned[arm], "archive": pair.read(receipt)["release"] if receipt.is_file() else None}
        if (scope / "RESULT.json").is_file():
            row["result"] = pair.read(scope / "RESULT.json")
            row["audit"] = pair.read(scope / "TRAJECTORY_AUDIT.json")
            row["replay"] = pair.read(scope / "REPLAY.json")
            assert row["audit"]["passed"] and row["replay"]["passed"] and row["archive"]
            scopes.append(scope)
        if (scope / "FAILURE.json").is_file():
            row["failure"] = pair.read(scope / "FAILURE.json")
        attempts = scope / "LONG_ATTEMPTS.jsonl"
        if attempts.is_file():
            with attempts.open() as stream:
                row["long_attempts"] = [json.loads(line) for line in stream]
        rows[arm] = row
    return {"start_xy": task["start_xy"], "goal_xy": task["goal_xy"], "reference": outcome,
            "arms": rows, "within_pair": pair.compare(*scopes) if len(scopes) == 2 else None}


def main():
    assert os.sched_getaffinity(0) == {4}
    results = {label: one_case(reference, root, tag) for label, reference, root, tag in CONDITIONS}
    with (OUT / "drive/RESULT.json").open("x") as stream:
        json.dump({"new_physical_steps": 0, "new_formal_tasks": 0, "conditions": results}, stream, indent=2, allow_nan=False)
        stream.write("\n")
    text = ["# A 走廊两个固定起点的长短承诺对照", "",
            "两套开发条件分别比较同一物理初态上的短控制与额外一次长动作候选。每个条件先验证物理参考。",
            "", "| 条件 | 候选 | 分类 | 实际步 | 完整停车步 | 末距 m | 现实最低净空 m | 归档 |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for label, result in results.items():
        for method, detail in result["arms"].items():
            terminal = detail.get("result", detail.get("failure", {}))
            distance, clearance = terminal.get("goal_distance_m"), terminal.get("minimum_actual_clearance_m")
            distance = f"{distance:.6f}" if distance is not None else "—"
            clearance = f"{clearance:.6f}" if clearance is not None else "—"
            archive = f"[实读回]({detail['archive']})" if detail["archive"] else "—"
            text.append(f"| {label} | {method} | {CLASS[detail['classification']]} | {terminal.get('actual_native', '—')} | "
                        f"{terminal.get('stop_native', '—')} | {distance} | {clearance} | {archive} |")
    for label, result in results.items():
        paired = result["within_pair"]
        attempts = result["arms"]["LONG"].get("long_attempts", [])
        text.extend(["", f"{label}为 `{result['start_xy']}`，参考已到达。长臂尝试 {len(attempts)} 项完整长证书，"
                     f"{sum(row['admitted'] for row in attempts)} 项通过。"])
        if paired:
            first = paired["first_distinct_command_native"]
            text.append(f"同模型、完整初态和实际首帧一致。状态轨迹共同覆盖 {paired['exact_common_native_prefix']:,} 个精确原生步。")
            text.append(f"第 {first:,} 步首次出现不同控制请求。" if first is not None else "共同覆盖内的控制请求均一致。")
    text.extend(["", "两种位置条件属于同地图开发，仍需在独立任务池验证泛化。原正式任务分母未变。"])
    with DOC.open("x") as stream:
        stream.write("\n".join(text)+"\n")


if __name__ == "__main__":
    main()
