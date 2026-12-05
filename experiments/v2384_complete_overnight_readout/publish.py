"""Close the overnight manuscript evidence through the spatially shifted pairs."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
OUT = RUNS / "v2384_complete_overnight_readout"
PAIR = RUNS / "v2382_shifted_crossing_pairs"
ROUTE = RUNS / "v2383_static_reverse_route_screen"
REPORT = ROOT / "docs/PHASE_OVERNIGHT_MECHANISM_RESULTS_20261206.md"


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+3900
    while not (PAIR / "QUEUE_EXIT").is_file():
        running = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2382-shifted-crossing-pair.service"])
        assert running.returncode == 0 and time.monotonic()+300 < deadline
        time.sleep(10)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    spec = importlib.util.spec_from_file_location("phase_v2384_transport", ROOT / "experiments/v2371_b_shifted_phase_pairs/dispatch.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    helper.WAVE = "phase-v2384-overnight"
    base = helper.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    assert (ROUTE / "QUEUE_EXIT").read_text().strip() == "0"
    source = ROOT / "experiments/v2383_static_reverse_route_screen"
    raw = ROUTE / "drive/RESULT.json"
    frozen = helper.publish(base, "route-screen", ROUTE, [raw, source / "PROTOCOL.md", source / "screen.py", ROUTE / "QUEUE.once", ROUTE / "OWNED_CHILD"])
    geometry = base.read(raw)
    statuses = PAIR / "ASSIGNMENTS.json"
    states = base.read(statuses)
    evidence = [frozen, statuses]
    interim = ["# Phase 通宵机制实验结果 · 2026-12-06", "",
               "静态对照包含两条约 8 m 的完整路线，每条各四候选，共 3 项到达、5 项安全拒绝。西向东 RP-CCR 引导版、RPP 和 DWA 到达。反向四候选均拒绝。反向新航向反馈实跑 12,015 步，在距目标 0.687 m 处安全停车。 [静态原表](V2330_STATIC_TERMINAL_ALIGNMENT_20261206.md) [反向变体回执](https://github.com/frank8763/phase-/releases/tag/phase-v2378-static-heading-reference-20261206)", "",
               "## 同源动态消融", "",
               "短臂和长臂在每个条件内共用初态、实测输入、命令域及完整停车监督。长臂仅增加已停稳时经完整证书准入的一次长动作。沿用原到达、安全及独审定义。", "",
               "| 条件 | 短臂终距 m | 长臂终距 m | 长臂结果 | 首次受控续行步 |",
               "| --- | ---: | ---: | --- | ---: |",
               "| B 原相位 | 2.033 | 0.397 | 补审核定实际到达 | 3480 |",
               "| B 相位 −4 s | 2.030 | 0.396 | 到达 | 3830 |",
               "| B 相位 +4 s | 2.040 | 0.406 | 到达 | 3020 |",
               "| A 起点一 | 2.288 | 2.288 | 安全拒绝 | — |",
               "| A 起点二 | 2.297 | 2.297 | 安全拒绝 | — |"]
    comparisons = {}
    for condition, state in states.items():
        label = "B 横穿位置 −0.30 m" if condition == "minus30" else "B 横穿位置 +0.30 m"
        if not state["pair_verified"]:
            interim.append(f"| {label} | {state['SHORT']} | {state['LONG']} | 配对证据未闭合 | — |")
            continue
        path = PAIR / condition / "PAIR/drive/RESULT.json"
        receipt = helper.receipt(f"phase-v2382-shifted-crossing-pair-{condition}-pair")
        proof = base.read(receipt)
        assert proof["verified_members"] > 0
        assert record.transport.sha(path.read_bytes()) == proof["git_readback"]["files"][str(path.relative_to(ROOT))]
        report = base.read(path)
        assert report["passed"]
        arms = report["arms"]
        trigger = report["causal_trigger_native"] if report["causal_trigger_native"] is not None else "—"
        classification = {"arrival": "到达", "safety_refusal": "安全拒绝", "other_nonarrival": "其他未到达"}[state["LONG"]]
        interim.append(f"| {label} | {arms['SHORT']['goal_distance_m']:.3f} | {arms['LONG']['goal_distance_m']:.3f} | {classification} | {trigger} |")
        comparisons[condition] = report
        evidence.extend((path, receipt))
    valid = sum(row["eligible_for_physical_reference"] for row in geometry["registered_route_variants"])
    interim += ["", "B 原相位长臂和 −4 s 短臂的初次技术删失仍保留，补审核验的是原实测轨迹。两个空间扰动条件的起点原先都未获得首帧回波，实际参考首次建立因果轨迹分别在 8.20 和 10.25 秒。当前证据支持对照条件内的续行机制，算法总体排序仍待独立任务验证。 [此前的完整论文图表](PHASE_OVERNIGHT_PAIRED_EVIDENCE_20261206.md) [相位敏感性记录](PHASE_SHIFTED_DYNAMIC_AND_STATIC_TRACKING_20261206.md)", "",
                f"静态反向终段的九项预登记几何变化中，{valid} 项同时满足原净空、路径曲率和给定追踪偏差下界，未重跑任何原正式项。", ""]
    record.save(REPORT, "\n".join(interim).encode())
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"shifted_location_states": states, "shifted_location_pairs": comparisons,
        "eligible_static_redesigns": valid, "static_redesigns_screened": len(geometry["registered_route_variants"]),
        "new_formal_tasks": 0, "new_physical_steps_in_readout": 0}))
    helper.publish(base, "mechanism-results", OUT, [HERE / "publish.py", REPORT, result, *evidence])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
