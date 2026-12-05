"""Collect and plot measured full-course static trajectories."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2323_global_static_pair"
KEY = "west_east_full"
REPORT = ROOT / "docs/V2323_GLOBAL_STATIC_PAIR_20261205.md"
FIGURE = ROOT / "docs/figures/v2323_west_east_full_paths.png"
COLORS = {"REFERENCE": "#55575b", "RP-CCR": "#8d3970", "RP-CCR-MARGIN": "#ce6254",
          "RPP": "#b16414", "DWA": "#1769aa", "MPPI": "#148263"}


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect(method, preflight):
    scope = OUT / KEY / method / "drive"
    terminal = read(scope / "RESULT.json")
    failure = read(scope / "FAILURE.json")
    archive = read(ROOT / "runs" / f"phase-v2323-west-east-full-{method.lower()}-20261205-transport/REMOTE_CLOSURE.json")
    checks = ["REPLAY.json", "TRACE_AUDIT.json", "INDEPENDENT_AUDIT.json"]
    if method != "REFERENCE":
        checks.append("PAIR_AUDIT.json")
    evidence = {name: bool((read(scope / name) or {}).get("passed")) for name in checks}
    performance = {}
    classification = "未执行"
    if failure or (terminal and not all(evidence.values())):
        classification = "技术删失"
    elif terminal:
        if terminal["development_pose_arrival"]:
            classification = "到达"
        elif terminal["termination"].startswith("RPCCR_LIVE_PROFILE_REJECTED:") or terminal["termination"] in (
            "COMMON_COMMAND_DOMAIN_REFUSAL", "PREDICTED_COLLISION_RECOVERY_LIMIT"):
            classification = "拒绝"
        else:
            classification = "未到达"
        with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            xy = trace["qpos"][:, :2]
            cross = np.flatnonzero(xy[:, 0] >= 0)
            performance = {
                "x_max_m": float(xy[:, 0].max()), "track_length_m": float(np.linalg.norm(np.diff(xy, axis=0), axis=1).sum()),
                "initial_center_x_m": -4.0,
                "first_cross_x0_native": int(cross[0] + 1) if len(cross) else None,
            }
    if failure and (scope / "vehicle/NATIVE_TRACE.npz").is_file():
        with np.load(scope / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
            performance["x_max_m"] = float(trace["qpos"][:, 0].max())
    return {
        "method": method, "classification": classification, "zero_step_preflight_passed": preflight,
        "terminal": terminal, "failure": failure, "evidence": evidence, "archive": archive,
        "replay": read(scope / "REPLAY.json"), "performance": performance,
        "profile_proof": read(scope / "profile/RPCCR_LIVE_PROFILE_PROOF.json"),
        "profile_refusal": read(scope / "profile/RPCCR_LIVE_PROFILE_REJECTION.json"),
    }


def plot(task, rows):
    known = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    figure, (map_ax, progress_ax) = plt.subplots(2, 1, figsize=(10.5, 7.8),
                                                 gridspec_kw={"height_ratios": [1.7, 1.]})
    for x, y, a, b in known["known_rectangles"]:
        map_ax.add_patch(Rectangle((x-a, y-b), 2*a, 2*b, color="#d9dcdf"))
    for x, y, radius in known["known_circles"]:
        map_ax.add_patch(Circle((x, y), radius, color="#d9dcdf"))
    route = np.asarray(task["path"])
    centers = route[:, :2] + .3 * np.column_stack((np.cos(route[:, 2]), np.sin(route[:, 2])))
    map_ax.plot(*centers.T, ":", color="#8e969d", label="Public route")
    for row in rows:
        name = row["method"]
        path = OUT / KEY / name / "drive/vehicle/NATIVE_TRACE.npz"
        if not path.is_file():
            continue
        with np.load(path, allow_pickle=False) as trace:
            xy = np.vstack([task["start_xy"], trace["qpos"][:, :2]])
            time = np.r_[0., trace["time"]]
        if row["terminal"] is None:
            map_ax.plot(*xy.T, color=COLORS[name], label=f"{name} interrupted", linewidth=1.5, linestyle="-.")
            map_ax.scatter(*xy[-1], marker="x", color=COLORS[name], zorder=6)
            progress_ax.plot(time, xy[:, 0], color=COLORS[name], linewidth=1.5, linestyle="-.")
            continue
        n = row["terminal"]["normal_native"]
        map_ax.plot(*xy[:n + 1].T, color=COLORS[name], label=name, linewidth=1.65)
        map_ax.plot(*xy[n:].T, "--", color=COLORS[name], linewidth=1.3)
        map_ax.scatter(*xy[-1], facecolors="none", edgecolors=COLORS[name], s=35, zorder=5)
        progress_ax.plot(time[:n + 1], xy[:n + 1, 0], color=COLORS[name], linewidth=1.65)
        progress_ax.plot(time[n:], xy[n:, 0], "--", color=COLORS[name], linewidth=1.3)
    map_ax.scatter(*task["start_xy"], marker="x", color="black", zorder=6)
    map_ax.scatter(*task["goal_xy"], marker="*", color="black", zorder=6)
    map_ax.add_patch(Circle(task["goal_xy"], .45, fill=False, linestyle=":",
                           edgecolor="#898e93", linewidth=1.1))
    map_ax.set(xlim=(-4.95, 4.95), ylim=(-3.0, .62), xlabel="x (m)", ylabel="y (m)",
               title="West–East full-course static physical trajectories")
    map_ax.set_aspect("equal")
    map_ax.grid(alpha=.15)
    progress_ax.axhline(0, linestyle="--", linewidth=.8, color="#9ca2a6")
    progress_ax.set(xlabel="Simulation time (s)", ylabel="East–west x (m)", ylim=(-4.25, 4.25))
    progress_ax.grid(alpha=.2)
    handles, names = map_ax.get_legend_handles_labels()
    figure.legend(handles, names, loc="lower center", ncol=4, frameon=False)
    figure.subplots_adjust(bottom=.17, hspace=.35)
    FIGURE.parent.mkdir(exist_ok=True)
    figure.savefig(FIGURE, dpi=180, bbox_inches="tight")
    plt.close(figure)


def main():
    task = read(OUT / "TASKS.json")["tasks"][KEY]
    preflight = {row["method"]: row["passed"] for row in (read(OUT / "PREFLIGHT.json") or [])}
    rows = [collect(name, preflight.get(name)) for name in COLORS]
    complete = [row for row in rows if row["terminal"] and all(row["evidence"].values())]
    verified = [row for row in rows if row["archive"]]
    native = sum(row["terminal"]["fully_recorded_native"] for row in complete)
    replay = sum(row["replay"]["replay_native"] for row in complete)
    reclaimed = sum(row["archive"]["reclaimed_allocated_bytes"] for row in verified)
    lines = [
        "# V2323 West–East 全局静态配对开发", "",
        f"原起点 (-4, -2)，原目标 (4, -2)，直线距离 **{task['start_goal_distance_m']:.1f} m**。"
        f"公开引导路线长 {task['path_length_m']:.3f} m，由西向东穿过中央缺口。"
        "五个候选包含两版 RP-CCR 和三个对照方法。参考加候选共六个登记分支。", "",
        "| 方法 | 到达结果 | 正常步 | 停车步 | 最东 x (m) | 终距 m | 航向误差 rad | 最小净空 m | 归档 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        terminal = row["terminal"] or {}
        data = row["performance"]
        closure = row["archive"]
        fields = [row["method"], row["classification"]]
        failure = row["failure"] or {}
        actual_prefix = failure.get("actual_native")
        fields += [str(terminal.get("normal_native", f"{actual_prefix}（中止）" if actual_prefix else "—")),
                   str(terminal.get("stop_native", "—"))]
        fields += [f"{data['x_max_m']:.3f}" if data else "—"]
        fields += [f"{terminal[k]:.3f}" if k in terminal else "—" for k in (
            "goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        fields += [f"[实读核验]({closure['release']})" if closure else "—"]
        lines.append("| " + " | ".join(fields) + " |")
    lines += ["", f"全链闭合 {len(complete)} 项，物理记录 {native:,} 步、精确重放 {replay:,} 步。"
              f"已回读 {len(verified)} 个 Release，清理临时传输副本 {reclaimed / 1024**2:.2f} MiB。"]
    lines += ["", "各分支结束原因", ""]
    for row in rows:
        terminal, failure = row["terminal"] or {}, row["failure"] or {}
        cause = terminal.get("termination") or failure.get("error") or failure.get("stage")
        if cause is None:
            cause = "零步入口失败" if row["zero_step_preflight_passed"] is False else "未启动"
        lines.append(f"- {row['method']} 结束于 {cause}。")
    lines += ["", "RPP 与 MPPI 使用同一路线，DWA 使用该路线的公开中继点，两版 RP-CCR 基于当前状态和公开地图独立生成控制序列。"
              "该场景可检验全局覆盖与航向储备的配对差异，正式任务新增为 0。", ""]
    if complete:
        plot(task, rows)
        lines += ["实线为正常控制轨迹，短虚线为停车段，空心圆为停稳位置。", "",
                  "![全局静态轨迹](figures/v2323_west_east_full_paths.png)", ""]
    REPORT.write_text("\n".join(lines))
    (OUT / "SUMMARY.json").write_text(json.dumps({
        "task": task["task_id"], "actual_native": native, "replayed_native": replay,
        "verified_releases": len(verified), "reclaimed": reclaimed, "formal": 0, "dynamic": 0, "rows": rows,
    }, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
