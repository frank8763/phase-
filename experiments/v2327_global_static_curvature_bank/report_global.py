"""Summarize the audited global static chronology and the shared-bank comparison."""
from collections import Counter
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2327_global_static_curvature_bank"
KEY = "west_east_full"
NAMES = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
SCOPE_NAMES = {
    2323: "v2323_global_static_pair", 2324: "v2324_global_static_renewal",
    2325: "v2325_global_static_common_guard", 2326: "v2326_global_static_bound_allocator",
    2327: "v2327_global_static_curvature_bank",
}
FIGURE = ROOT / "docs/figures/v2327_global_static_curvature_paths.png"
REPORT = ROOT / "docs/V2324_V2327_GLOBAL_STATIC_RECOVERY_20261205.md"


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect(version, method):
    path = ROOT / "runs" / SCOPE_NAMES[version] / KEY / method / "drive"
    result, failure = read(path / "RESULT.json"), read(path / "FAILURE.json")
    replay = read(path / "REPLAY.json")
    audit = read(path / "INDEPENDENT_AUDIT.json")
    guard = read(path / "COMMON_GUARD_AUDIT.json")
    bank = read(path / "CURVATURE_BANK_AUDIT.json")
    extra = bank if version == 2327 else guard if version == 2326 else audit
    if failure or (result and not (extra and extra["passed"])):
        outcome = "技术删失"
    elif not result:
        outcome = "未执行"
    elif result["development_pose_arrival"]:
        outcome = "到达"
    elif any(token in result["termination"] for token in ("REFUS", "REJECTED")):
        outcome = "安全或命令域拒绝"
    else:
        outcome = "未到达"
    tag = f"phase-v{version}-west-east-{method.lower()}-20261205"
    if version == 2323:
        tag = f"phase-v{version}-west-east-full-{method.lower()}-20261205"
    if version == 2324:
        tag = "phase-v2324-west-east-full-renewal-20261205"
    remote = read(ROOT / "runs" / (tag+"-transport") / "REMOTE_CLOSURE.json")
    measure = {}
    if result:
        with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as native:
            pos = native["qpos"][:, :2]
            measure["track_length_m"] = float(np.linalg.norm(np.diff(pos, axis=0), axis=1).sum())
            measure["maximum_x_m"] = float(pos[:, 0].max())
            crosses = np.flatnonzero(pos[:, 0] >= 0)
            measure["cross_x0_native"] = int(crosses[0] + 1) if len(crosses) else None
    return {"version": version, "method": method, "terminal": result, "failure": failure,
            "outcome": outcome, "measurement": measure, "guard": guard, "bank": bank,
            "replay": replay, "audit": audit, "closure": remote}


def render_task(task, rows):
    script = ROOT / "experiments/v2325_global_static_common_guard/report_guarded.py"
    spec = importlib.util.spec_from_file_location("guarded_plot", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.OUT, module.FIGURE = OUT, FIGURE
    module.figure(task, rows)


def main():
    task = read(OUT / "TASKS.json")["tasks"][KEY]
    rows = [collect(2323, method) for method in ("REFERENCE", "RP-CCR", "RP-CCR-MARGIN", "RPP", "DWA", "MPPI")]
    rows += [collect(2324, "RP-CCR-RENEWAL"), collect(2325, "RP-CCR-GUIDED")]
    rows += [collect(version, method) for version in (2326, 2327) for method in NAMES]
    codes = [row for row in rows if row["version"] == 2327]
    counts = Counter(row["outcome"] for row in codes)
    valid = [row for row in rows if row["terminal"] and row["replay"] and row["replay"]["passed"]
             and row["audit"] and row["audit"]["passed"]]
    verified = [row for row in rows if row["closure"]]
    safety = read(ROOT / "runs" / SCOPE_NAMES[2324] / "DWA_SAFETY_STOP_REPLAY.json")
    renewal = read(ROOT / "runs" / SCOPE_NAMES[2325] / "V2324_RENEWAL_AUDIT_RECOVERED.json")
    binding = read(OUT / "PRODUCTION_MODEL_QUALIFICATION.json")
    preflight = read(OUT / "BANK_QUALIFICATION.json")
    native = sum(row["terminal"]["fully_recorded_native"] for row in valid)
    replay = sum(row["replay"]["replay_native"] for row in valid)
    reclaimed = sum(row["closure"]["reclaimed_allocated_bytes"] for row in verified)
    lines = [
        "# V2324–V2327 八米全局静态验证", "",
        f"复用原 WEST_EAST 起点 (-4, -2) 至目标 (4, -2)，首尾距 8.0 m，公共路线长 "
        f"{task['path_length_m']:.3f} m。所有对照在同一已知场地，按实测跨越 x=0、停稳位姿和安全门分开计数。", "",
        f"V2323 原 RP-CCR 与航向储备版均停在目标前 4.915 m。V2324 在与原版数值完全一致的 "
        f"{renewal['prefix_native']:,} 步后，从实测停稳状态重新规划。新计划含 "
        f"{renewal['checked'][-1]['reverse_requested_native']:,} 步倒车，完整停车预测净空通过，前进命令域拒绝。", "",
        f"V2323 的 RPP 完整到达。DWA 第 {safety['replayed_native']:,} 步触发原净空门，"
        f"实测净空 {safety['failed_native_clearance_m']:.6f} m。含失败步完整数值重放误差 0，"
        "原运行没有完整停车，继续保留中止。MPPI 作为原批未执行项保留。", "",
        "V2325 首次接线在第 5 步之后拒绝了生产端真实前轮目标。V2326 改用同一生产分配器进行预测，"
        f"六个固定实录输入的最大误差 {binding['max_error']:.3g}。原命令与同曲率减速在八米任务起点无法保持预测停车净空。"
        "V2327 固定加入一半、四分之一及零曲率候选，四个方法共用同一个监督器、命令域和公开路线。", "",
        f"起点 RP-CCR 参考原命令的完整停车下界为 {preflight['predictions'][0]['stop_2200_lower_m']:.6f} m。"
        f"第一个合格候选为 {next(row for row in preflight['predictions'] if row['accepted'])['request']}，"
        "预测门槛保持 0.243534 m。", "",
        "| 轮次 | 方法 | 结果 | 正常步 | 跨中心步 | 终距 m | 航向误差 rad | 最小净空 m | 候选替换次数 | 归档 |",
        "| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        f = row["failure"] or {}
        t = row["terminal"] or {}
        b = row["bank"] or {}
        m = row["measurement"]
        remote = row["closure"]
        fields = [str(row["version"]), row["method"], row["outcome"],
                  str(t.get("normal_native", f.get("actual_native", "—"))),
                  str(m.get("cross_x0_native") or "—")]
        fields += [f"{t[key]:.3f}" if key in t else "—" for key in (
            "goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        fields += [str(b.get("descent_options_used", "—")),
                   f"[实读回]({remote['release']})" if remote else "—"]
        lines.append("| " + " | ".join(fields) + " |")
    lines += ["", f"完整停车与原独审闭合 {len(valid)} 项，共 {native:,} 实际原生步与 {replay:,} 精确重放步。"
              f"另核验了 DWA {safety['replayed_native']:,} 步的原安全中止证据。"
              f"共 {len(verified)} 个独立远端归档实际回读，清理临时传输副本 {reclaimed/1024**2:.2f} MiB。", "",
              "结论适用于这条八米已暴露路线和声明的整套配置。实际到达与安全拒绝分别统计。"
              "RP-CCR 引导原型基于公开路线和当前车辆状态，原规划器结果在表格保留。正式及动态新增为零。", ""]
    if any(row["terminal"] for row in codes):
        render_task(task, codes)
        lines += ["![全局静态配对轨迹](figures/v2327_global_static_curvature_paths.png)", ""]
    REPORT.write_text("\n".join(lines))
    (OUT / "SUMMARY.json").write_text(json.dumps({
        "task": KEY, "counts": counts, "actual_native_with_full_stop": native,
        "exact_replayed_with_full_stop": replay, "verified_archives": len(verified),
        "allocation_reclaimed": reclaimed, "dwa_safety_replay": safety,
        "rows": rows, "new_formal": 0, "new_dynamic": 0,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
