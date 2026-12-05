"""Collect the four-centimeter entry experiment and display physical trajectories."""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2328_global_static_entry_clearance"
KEY = "west_east_full"
COLORS = {"REFERENCE": "#606468", "RP-CCR-GUIDED": "#8a3a6b",
          "RPP": "#b56619", "DWA": "#1e68a1", "MPPI": "#198567"}
REPORT = ROOT / "docs/V2328_GLOBAL_STATIC_ENTRY_CLEARANCE_20261205.md"
FIGURE = ROOT / "docs/figures/v2328_full_static_entry_paths.png"


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect(method):
    raw = OUT / KEY / method / "drive"
    terminal, failure = read(raw / "RESULT.json"), read(raw / "FAILURE.json")
    closure = read(ROOT / "runs" / f"phase-v2328-west-east-{method.lower()}-20261205-transport/REMOTE_CLOSURE.json")
    bank = read(raw / "CURVATURE_BANK_AUDIT.json")
    independent = read(raw / "INDEPENDENT_AUDIT.json")
    replay = read(raw / "REPLAY.json")
    checks = [(independent or {}).get("passed"), (replay or {}).get("passed")]
    if method != "REFERENCE":
        checks.append((bank or {}).get("passed"))
    if failure or (terminal and not all(checks)):
        status = "技术删失"
    elif not terminal:
        status = "未执行"
    elif terminal["development_pose_arrival"]:
        status = "到达"
    elif "REFUS" in terminal["termination"]:
        status = "安全拒绝"
    else:
        status = "未到达"
    measurement = {}
    trace = raw / "vehicle/NATIVE_TRACE.npz"
    if trace.is_file():
        with np.load(trace, allow_pickle=False) as native:
            xy = native["qpos"][:, :2]
            crosses = np.flatnonzero(xy[:, 0] >= 0)
            measurement = {"cross_native": int(crosses[0]+1) if len(crosses) else None,
                           "max_x_m": float(xy[:, 0].max()),
                           "traveled_m": float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum())}
    return {"method": method, "status": status, "terminal": terminal, "failure": failure,
            "guard": read(raw / "COMMON_GUARD_AUDIT.json"), "bank": bank, "closure": closure,
            "measurement": measurement, "replay": replay, "full_chain": bool(terminal and all(checks))}


def plot(task, rows):
    known = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), gridspec_kw={"height_ratios": [1.55, 1.]})
    top, bottom = axes
    for x, y, a, b in known["known_rectangles"]:
        top.add_patch(Rectangle((x-a, y-b), 2*a, 2*b, color="#dce0e4"))
    for x, y, r in known["known_circles"]:
        top.add_patch(Circle((x, y), r, color="#dce0e4"))
    route = np.asarray(task["path"])
    center = route[:, :2] + .3*np.column_stack((np.cos(route[:, 2]), np.sin(route[:, 2])))
    top.plot(*center.T, color="#828c94", linestyle=":", label="Shared route")
    for row in rows:
        name = row["method"]
        if not row["measurement"]:
            continue
        trace = OUT / KEY / name / "drive/vehicle/NATIVE_TRACE.npz"
        with np.load(trace, allow_pickle=False) as data:
            xy = np.vstack([task["start_xy"], data["qpos"][:, :2]])
            time = np.r_[0., data["time"]]
        result = row["terminal"]
        n = result["normal_native"] if result else len(xy)-1
        linestyle = "-" if result else "-."
        top.plot(*xy[:n+1].T, linestyle, color=COLORS[name], linewidth=1.45, label=name)
        bottom.plot(time[:n+1], xy[:n+1, 0], linestyle, color=COLORS[name], linewidth=1.45)
        if result:
            top.plot(*xy[n:].T, "--", color=COLORS[name], linewidth=1.1)
            bottom.plot(time[n:], xy[n:, 0], "--", color=COLORS[name], linewidth=1.1)
            top.scatter(*xy[-1], facecolors="none", edgecolors=COLORS[name], zorder=4)
        else:
            top.scatter(*xy[-1], marker="x", color=COLORS[name], zorder=4)
    top.scatter(*task["start_xy"], marker="x", color="black")
    top.scatter(*task["goal_xy"], marker="*", color="black")
    top.add_patch(Circle(task["goal_xy"], .45, fill=False, linestyle=":", edgecolor="#93979d"))
    top.set(xlim=(-4.95, 4.95), ylim=(-2.9, .5), xlabel="x (m)", ylabel="y (m)",
            title="Full static West–East task with a 4 cm entry offset")
    top.set_aspect("equal")
    bottom.set(xlabel="Simulation time (s)", ylabel="East–west x (m)", ylim=(-4.25, 4.35))
    bottom.axhline(0, linestyle="--", linewidth=.7, color="#9aa0a5")
    for axis in axes:
        axis.grid(alpha=.17)
    handles, names = top.get_legend_handles_labels()
    fig.legend(handles, names, loc="lower center", ncol=3, frameon=False)
    fig.subplots_adjust(bottom=.18, hspace=.39)
    fig.savefig(FIGURE, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    task = read(OUT / "TASKS.json")["tasks"][KEY]
    rows = [collect(method) for method in COLORS]
    counts = Counter(row["status"] for row in rows if row["method"] != "REFERENCE")
    valid = [row for row in rows if row["full_chain"]]
    closed = [row for row in rows if row["closure"]]
    native = sum(row["terminal"]["actual_native"] for row in valid)
    replay = sum(row["replay"]["replay_native"] for row in valid)
    reclaimed = sum(row["closure"]["reclaimed_allocated_bytes"] for row in closed)
    intro = [
        "# V2328 八米静态起点裕度对照", "",
        f"起点西端 y 由 −2.00 改为 −1.96 m，在 1.60 m 入口段衰减回原路线，"
        f"原目标 (4, −2, 0) 保持。公共路径长 {task['path_length_m']:.3f} m，"
        f"事前连续整车几何下界 {task['continuous_static_clearance_lower_m']:.6f} m。"
        "本轮四法共用真实配对、路线和同一五步加完整停车监督。", "",
        "| 方法 | 实际结果 | 正常步 | 跨中心步 | 终距 m | 航向 rad | 实测最小净空 m | 替换命令 | 档案 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        t = row["terminal"] or {}
        time = row["measurement"].get("cross_native")
        final = row["closure"]
        b = row["bank"] or {}
        cells = [row["method"], row["status"], str(t.get("normal_native", "—")), str(time or "—")]
        cells += [f"{t[key]:.3f}" if key in t else "—" for key in (
            "goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        cells.extend([str(b.get("descent_options_used", "—")),
                      f"[已实读]({final['release']})" if final else "—"])
        intro.append("| " + " | ".join(cells) + " |")
    intro += ["", f"含参考的全链闭合 {len(valid)} 项，实际记录 {native:,} 步、精确重放 {replay:,} 步。"
              f"核验 {len(closed)} 个独立归档，移除 {reclaimed/1024**2:.2f} MiB 临时传输副本。", "",
              "这是起点裕度干预下的同地图配对开发。V2323–V2327 原起点的结果单独保存。正式与动态任务新增均为零。", ""]
    geometry = read(OUT / "TERMINAL_MEASURED_GEOMETRY.json")
    if geometry:
        intro += [f"RP-CCR 引导原型在第 {geometry['first_crossing_native']:,} 步跨过 x=0，"
                  f"实测行进 {geometry['actual_travel_m']:.3f} m。停前最后 {geometry['rejected_options_at_terminal']} "
                  f"条候选中最好的停车净空预测为 {geometry['best_rejected_terminal_tail_lower_m']:.6f} m，"
                  f"低于原门 {geometry['unchanged_gate_m']:.6f} m。对已执行的停车用独立保守矩形复算，"
                  f"最低净空 {geometry['actual_stop_fixed_rectangle_clearance_min_m']:.6f} m。", ""]
    retry = ROOT / "runs/v2329_global_static_stop_retry/west_east_full/RP-CCR-RECOVER/drive"
    renewal = read(retry / "RESULT.json")
    renewal_audit = read(retry / "TERMINAL_RETRY_AUDIT.json")
    renewal_archive = read(ROOT / "runs/phase-v2329-west-east-recover-20261205-transport/REMOTE_CLOSURE.json")
    if renewal and renewal_audit and renewal_archive and renewal_audit["resumptions"]:
        first = renewal_audit["resumptions"][0]
        origin = renewal_audit["original_common_prefix"]
        intro += ["## 单次实测停车恢复", "",
                  f"V2329 与 V2328 引导原型共有的前 {origin:,} 实际控制步在状态、控制与 mocap 上逐值一致。"
                  f"第 {first:,} 步恢复，从第 {origin:,} 步开始共停车 {(first-origin)*.01:.2f} 秒。"
                  f"恢复后执行 {renewal['normal_native']-first} 步前进，终距 {renewal['goal_distance_m']:.3f} m，"
                  f"航向误差 {renewal['heading_error_rad']:.3f} rad，最低实测净空 "
                  f"{renewal['minimum_actual_clearance_m']:.3f} m。仍以停车预测拒绝结束。"
                  f"[原记录与附加审计]({renewal_archive['release']})", ""]
    if valid:
        plot(task, rows)
        intro += ["![八米静态入口裕度对照轨迹](figures/v2328_full_static_entry_paths.png)", ""]
    REPORT.write_text("\n".join(intro))
    (OUT / "SUMMARY.json").write_text(json.dumps({
        "counts": counts, "actual_native": native, "replayed_native": replay,
        "verified_releases": len(closed), "reclaimed_allocated_bytes": reclaimed,
        "new_formal": 0, "new_dynamic": 0, "rows": rows, "rpccr_terminal_geometry": geometry,
        "separate_terminal_retry": {"result": renewal, "audit": renewal_audit, "archive": renewal_archive},
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
