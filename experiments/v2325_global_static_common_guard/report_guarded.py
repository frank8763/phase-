"""Report paired static safety supervision and preserve the renewal contrast."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2325_global_static_common_guard"
PARENT = ROOT / "runs/v2323_global_static_pair"
RENEWAL = ROOT / "runs/v2324_global_static_renewal"
KEY = "west_east_full"
METHODS = ("RP-CCR-GUIDED", "RPP", "DWA", "MPPI")
COLORS = ("#88376c", "#b36b17", "#1b67a3", "#1a8569")
REPORT = ROOT / "docs/V2324_V2325_STATIC_GLOBAL_REPAIR_20261205.md"
FIGURE = ROOT / "docs/figures/v2325_global_static_guarded_paths.png"


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect(method):
    scope = OUT / KEY / method / "drive"
    result = read(scope / "RESULT.json")
    failure = read(scope / "FAILURE.json")
    audit = read(scope / "COMMON_GUARD_AUDIT.json")
    closure = read(ROOT / "runs" / f"phase-v2325-west-east-{method.lower()}-20261205-transport/REMOTE_CLOSURE.json")
    replay = read(scope / "REPLAY.json")
    if failure:
        status = "技术删失"
    elif not result:
        status = "未执行"
    elif not audit or not audit["passed"]:
        status = "技术删失"
    elif result["development_pose_arrival"]:
        status = "到达"
    elif result["termination"] in ("COMMON_STATIC_PREDICTION_AND_BRAKE_REFUSED",
                                     "COMMON_COMMAND_DOMAIN_REFUSAL", "PREDICTED_COLLISION_RECOVERY_LIMIT"):
        status = "安全拒绝"
    else:
        status = "未到达"
    return {"method": method, "status": status, "terminal": result, "failure": failure,
            "guard_audit": audit, "replay": replay, "closure": closure}


def figure(task, rows):
    known = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    fig, (map_ax, progress) = plt.subplots(2, 1, figsize=(10, 7),
                                            gridspec_kw={"height_ratios": [1.7, 1]})
    for x, y, a, b in known["known_rectangles"]:
        map_ax.add_patch(Rectangle((x-a, y-b), 2*a, 2*b, color="#dce0e3"))
    for x, y, r in known["known_circles"]:
        map_ax.add_patch(Circle((x, y), r, color="#dce0e3"))
    route = np.asarray(task["path"])
    xy = route[:, :2] + .3 * np.column_stack((np.cos(route[:, 2]), np.sin(route[:, 2])))
    map_ax.plot(*xy.T, ":", color="#8b9197", label="Public route")
    cases = [(PARENT, "RP-CCR", "#64676c", "Original RP-CCR")]
    cases += [(OUT, row["method"], color, row["method"])
              for row, color in zip(rows, COLORS) if row["terminal"]]
    for parent, method, color, label in cases:
        drive = parent / KEY / method / "drive"
        result = read(drive / "RESULT.json")
        with np.load(drive / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            xy = np.vstack([task["start_xy"], trace["qpos"][:, :2]])
            ts = np.r_[0., trace["time"]]
        n = result["normal_native"]
        map_ax.plot(*xy[:n+1].T, color=color, label=label, linewidth=1.5)
        map_ax.plot(*xy[n:].T, "--", color=color, linewidth=1)
        map_ax.scatter(*xy[-1], facecolors="none", edgecolors=color, zorder=5)
        progress.plot(ts[:n+1], xy[:n+1, 0], color=color)
        progress.plot(ts[n:], xy[n:, 0], "--", color=color, linewidth=1)
    map_ax.scatter(*task["start_xy"], marker="x", color="black", zorder=6)
    map_ax.scatter(*task["goal_xy"], marker="*", color="black", zorder=6)
    map_ax.add_patch(Circle(task["goal_xy"], .45, fill=False, linestyle=":", edgecolor="#93979d"))
    map_ax.set(xlim=(-4.9, 4.9), ylim=(-2.9, .45), xlabel="x (m)", ylabel="y (m)",
               title="Eight-meter static navigation with the common brake supervisor")
    map_ax.set_aspect("equal")
    progress.set(xlabel="Simulation time (s)", ylabel="East–west x (m)", ylim=(-4.2, 4.3))
    progress.axhline(0, linestyle="--", linewidth=.7, color="#8b9197")
    for ax in (map_ax, progress):
        ax.grid(alpha=.15)
    handles, labels = map_ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False)
    fig.subplots_adjust(bottom=.18, hspace=.34)
    fig.savefig(FIGURE, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    task = read(OUT / "TASKS.json")["tasks"][KEY]
    rows = [collect(method) for method in METHODS]
    base = read(PARENT / KEY / "RP-CCR/drive/RESULT.json")
    renewal = read(RENEWAL / KEY / "RP-CCR-RENEWAL/drive/RESULT.json")
    inbound = read(OUT / "V2324_RENEWAL_AUDIT_RECOVERED.json")
    dwa = read(RENEWAL / "DWA_SAFETY_STOP_REPLAY.json")
    verified = [row for row in rows if row["closure"]]
    complete = [row for row in rows if row["guard_audit"] and row["replay"]]
    native = sum(row["terminal"]["fully_recorded_native"] for row in complete)
    replay = sum(row["replay"]["replay_native"] for row in complete)
    reclaimed = sum(row["closure"]["reclaimed_allocated_bytes"] for row in verified)
    heading = [
        "# V2324–V2325 同一八米静态全局任务的 RP-CCR 修复验证", "",
        f"V2323 原版执行 {base['normal_native']:,} 步后距目标 {base['goal_distance_m']:.3f} m。"
        "航向预测储备版得到相同实际结果。用实测停稳状态续规划时，"
        f"V2324 与原版共有前缀 {inbound['prefix_native']:,} 步，全状态误差 {inbound['prefix_max_error']:.0f}。"
        f"下一计划含 {inbound['checked'][-1]['reverse_requested_native']:,} 步倒车，超过任务前进命令域，实际正常步数 {renewal['normal_native']:,}。", "",
        f"V2323 DWA 的失败前缀与失败步全部精确重放。第 {dwa['replayed_native']:,} 步实际净空 "
        f"{dwa['failed_native_clearance_m']:.6f} m，低于 0.15 m 门槛，异常接触为零。"
        "原轮保留安全中止与未执行的 MPPI。", "",
        "V2325 四法均接收原公共路线，按同一个前缀加完整停车的预测监督器派发。"
        "RP-CCR 引导原型由实测位姿生成跟随提案，再施加原 RP-CCR 的预测合同。", "",
        "| 方法 | 结果 | 正常步 | 跨中心 x=0 步 | 终距 m | 航向 rad | 最小净空 m | 降速 / 拒绝 | 归档 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        t = row["terminal"] or {}
        a = row["guard_audit"] or {}
        link = f"[实读回]({row['closure']['release']})" if row["closure"] else "—"
        cells = [row["method"], row["status"], str(t.get("normal_native", "—")),
                 str(a.get("first_cross_x0_native") or "—")]
        cells += [f"{t[k]:.3f}" if k in t else "—" for k in (
            "goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        cells += [f"{a['reduced_speed_controls']} / {a['guard_refusals']}" if a else "—", link]
        heading.append("| " + " | ".join(cells) + " |")
    heading += ["", f"本轮完整记录 {native:,} 步、精确重放 {replay:,} 步，"
                f"已核验 {len(verified)} 个 Release，回收 {reclaimed / 1024**2:.2f} MiB 临时副本。"
                "全长任务是在同一已知静态地图上的重复开发，正式及动态新增均为零。", ""]
    if complete:
        figure(task, rows)
        heading += ["![八米实跑轨迹与纵向进度](figures/v2325_global_static_guarded_paths.png)", ""]
    REPORT.write_text("\n".join(heading))
    (OUT / "SUMMARY.json").write_text(json.dumps({
        "task": KEY, "actual_native": native, "replayed_native": replay,
        "verified_releases": len(verified), "reclaimed_allocated_bytes": reclaimed,
        "rows": rows, "dwa_stop_replay": dwa, "renewal_audit": inbound,
        "formal": 0, "dynamic": 0,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
