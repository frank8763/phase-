"""Tabulate the four static methods and plot recorded physical trajectories."""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2322_static_paired_validation"
REPORT = ROOT / "docs/V2322_STATIC_PAIRED_VALIDATION_20261205.md"
FIGURE = ROOT / "docs/figures/v2322_static_paired_paths.png"
LABELS = {"east_passage_offset": ("横墙东侧偏移通道", "Offset passage east of partition"),
          "southwest_gentle_turn": ("西南缓弯", "Southwest gentle turn")}
METHODS = ("REFERENCE", "RPP", "DWA", "MPPI", "RP-CCR")
COLORS = {"REFERENCE": "#69727a", "RPP": "#b16414", "DWA": "#1769aa",
          "MPPI": "#148263", "RP-CCR": "#943166"}
ELAPSED_WITHOUT_ARRIVAL = {"NORMAL_HORIZON", "RPCCR_PROFILE_CADENCE_OR_END"}
REFUSALS = {"PREDICTED_COLLISION_RECOVERY_LIMIT", "COMMON_COMMAND_DOMAIN_REFUSAL"}


def read(path):
    return json.loads(path.read_text()) if path.is_file() else None


def collect(task, method):
    scope = OUT / task / method / "drive"
    result = read(scope / "RESULT.json")
    failure = read(scope / "FAILURE.json")
    tag = f"phase-v2322-{task.replace('_', '-')}-{method.lower()}-20261205"
    remote = read(ROOT / "runs" / f"{tag}-transport/REMOTE_CLOSURE.json")
    names = ["REPLAY.json", "TRACE_AUDIT.json", "INDEPENDENT_AUDIT.json"]
    if method != "REFERENCE":
        names.append("PAIR_AUDIT.json")
    checks = {name: bool((read(scope / name) or {}).get("passed")) for name in names}
    replay = read(scope / "REPLAY.json") or {}
    if failure is not None or (result is not None and not all(checks.values())):
        status = "技术删失"
    elif result is None:
        status = "未执行"
    elif result["development_pose_arrival"]:
        status = "到达"
    elif result["termination"] in ELAPSED_WITHOUT_ARRIVAL:
        status = "未到达"
    elif result["termination"] in REFUSALS or result["termination"].startswith("RPCCR_LIVE_PROFILE_REJECTED:"):
        status = "拒绝"
    else:
        status = "技术删失"
    return {"task": task, "method": method, "status": status, "checks": checks,
            "result": result, "failure": failure, "replay": replay, "remote": remote}


def plot(tasks, results):
    known = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    figure, panels = plt.subplots(1, len(tasks), figsize=(11, 5.6), squeeze=False)
    for axis, (key, task) in zip(panels[0], tasks.items()):
        for x, y, a, b in known["known_rectangles"]:
            axis.add_patch(Rectangle((x-a, y-b), 2*a, 2*b, color="#d7dade"))
        for x, y, radius in known["known_circles"]:
            axis.add_patch(Circle((x, y), radius, color="#d7dade"))
        path = np.asarray(task["path"])
        center = path[:, :2] + 0.3 * np.column_stack((np.cos(path[:, 2]), np.sin(path[:, 2])))
        axis.plot(*center.T, color="#b0b6bc", linestyle=":", label="Frozen route")
        bounds = [center]
        for row in results:
            if row["task"] != key or row["result"] is None:
                continue
            method = row["method"]
            trace = OUT / key / method / "drive/vehicle/NATIVE_TRACE.npz"
            with np.load(trace, allow_pickle=False) as record:
                xy = record["qpos"][:, :2]
            trajectory = np.vstack([task["start_xy"], xy])
            normal = row["result"]["normal_native"]
            axis.plot(*trajectory[:normal + 1].T, color=COLORS[method],
                      linewidth=1.5, alpha=.92, label=method)
            axis.plot(*trajectory[normal:].T, color=COLORS[method], linestyle="--", linewidth=1.6)
            axis.scatter(*xy[-1], marker="o", facecolors="none", edgecolors=COLORS[method], zorder=4)
            bounds.append(trajectory)
        axis.scatter(*task["start_xy"], marker="x", color="black", label="Start", zorder=5)
        axis.scatter(*task["goal_xy"], marker="*", color="black", label="Goal", zorder=5)
        axis.add_patch(Circle(task["goal_xy"], .45, fill=False, edgecolor="#a1a7ad",
                              linestyle="--", linewidth=1, label="Position tolerance"))
        values = np.concatenate(bounds)
        x0, y0 = values.min(axis=0) - .6
        x1, y1 = values.max(axis=0) + .6
        if key == "east_passage_offset":
            x0, x1, y0, y1 = -1.65, .28, -1.68, 1.68
        else:
            x0, y1 = min(x0, -5.0), max(y1, .25)
        axis.set(xlim=(x0, x1), ylim=(y0, y1), xlabel="x (m)", ylabel="y (m)", title=LABELS[key][1])
        axis.set_aspect("equal")
        axis.grid(alpha=.18)
    handles, names = zip(*(item for panel in panels[0]
                           for item in zip(*panel.get_legend_handles_labels())))
    legend = dict(zip(names, handles))
    figure.legend(legend.values(), legend.keys(), loc="lower center", ncol=4, frameon=False)
    figure.suptitle("Recorded body-center trajectories in two static tasks", fontsize=14)
    figure.subplots_adjust(bottom=.20, top=.87, wspace=.30)
    FIGURE.parent.mkdir(exist_ok=True)
    figure.savefig(FIGURE, dpi=180, bbox_inches="tight")
    plt.close(figure)


def turn_diagnosis(tasks, rows):
    key = "southwest_gentle_turn"
    task = tasks[key]
    row = next(row for row in rows if row["task"] == key and row["method"] == "MPPI")
    if row["status"] != "未到达":
        return None
    result = row["result"]
    path = OUT / key / "MPPI/drive"
    with np.load(path / "vehicle/NATIVE_TRACE.npz", allow_pickle=False) as trace:
        pose = trace["qpos"][:result["normal_native"]]
    distance = np.linalg.norm(pose[:, :2] - task["goal_xy"], axis=1)
    nearest = int(distance.argmin())
    w, x, y, z = pose[nearest, 3:7]
    yaw = np.arctan2(2 * (w*z + x*y), 1 - 2 * (y*y + z*z))
    with (path / "DECISIONS.jsonl").open() as journal:
        kinds = Counter(json.loads(line)["kind"] for line in journal)
    return {
        "nearest_native": nearest + 1, "nearest_distance_m": float(distance[nearest]),
        "nearest_heading_error_rad": float(abs(np.remainder(yaw - task["goal_yaw"] + np.pi,
                                                             2 * np.pi) - np.pi)),
        "final_distance_m": result["goal_distance_m"], "decision_kinds": dict(kinds),
    }


def main():
    tasks = read(OUT / "TASKS.json")["tasks"]
    rows = [collect(task, method) for task in tasks for method in METHODS]
    evidence = [row for row in rows if row["result"] and all(row["checks"].values())]
    candidates = [row for row in rows if row["method"] != "REFERENCE"]
    counts = Counter(row["status"] for row in candidates)
    verified = [row for row in rows if row["remote"]]
    actual = sum(row["result"]["fully_recorded_native"] for row in evidence)
    replay = sum(row["replay"]["replay_native"] for row in evidence)
    reclaimed = sum(row["remote"]["reclaimed_allocated_bytes"] for row in verified)
    lines = ["# V2322 两项真实静态配对验证", "",
             "两条任务在同一已知静态地图。按预设整车几何顺序筛选，先跑实际参考，再按配对初态、模型和首帧因果测距检查四个方法。"
             "每项保留 2,200 步停车，按停稳位置、航向和速度三条件判定到达。", "",
             f"四候选共 {len(candidates)} 项，"
             f"到达 {counts['到达']}，拒绝 {counts['拒绝']}，未到达 {counts['未到达']}，"
             f"技术删失 {counts['技术删失']}，未执行 {counts['未执行']}。"
             f"全链审核闭合 {len(evidence)} 项（含参考），完整记录 {actual:,} 步、精确重放 {replay:,} 步。"
             f"已实际核验 {len(verified)} 个远端归档，回收 {reclaimed / 1024**2:.2f} MiB 临时传输副本。", "",
             "| 场景 | 方法 | 结果 | 正常步 | 停车步 | 终距 m | 航向误差 rad | 最小净空 m | 终止原因 | 归档 |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |"]
    for row in rows:
        result = row["result"] or {}
        failure = row["failure"] or {}
        remote = row["remote"]
        archive = f"[已回读]({remote['release']})" if remote else "—"
        cause = result.get("termination", failure.get("error", failure.get("stage", "—"))).replace("|", "\\|")
        fields = [LABELS[row["task"]][0], row["method"], row["status"]]
        fields += [str(result.get(key, "—")) for key in ("normal_native", "stop_native")]
        fields += [f"{result[key]:.3f}" if key in result else "—" for key in (
            "goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        lines.append("| " + " | ".join(fields + [cause, archive]) + " |")
    if evidence:
        minimum = min(row["result"]["minimum_actual_clearance_m"] for row in evidence)
        contacts = sum(row["result"]["bad_contacts"] for row in evidence)
        error = max(row["replay"]["maximum_qpos_qvel_ctrl_mocap_error"] for row in evidence)
        lines += ["", f"全链闭合任务的最低实测净空 {minimum:.6f} m，异常接触 {contacts}，"
                  f"全状态、控制与 mocap 最大重放误差 {error:.3g}。"]
    diagnosis = turn_diagnosis(tasks, rows)
    if diagnosis:
        lines += ["", f"MPPI 缓弯最接近目标发生于第 {diagnosis['nearest_native']:,} 步，"
                  f"目标距离 {diagnosis['nearest_distance_m']:.3f} m，"
                  f"航向误差 {diagnosis['nearest_heading_error_rad']:.3f} rad，超过 0.15 rad 阈值。"
                  f"其后车辆继续前进，停稳时目标距离扩大到 {diagnosis['final_distance_m']:.3f} m。"
                  f"正常段 {diagnosis['decision_kinds'].get('APPLY', 0):,} 条命令实际执行。"]
    profile = read(OUT / "RPCCR_SAVED_PROFILE_DIAGNOSIS.json")
    if profile:
        lines += ["", f"RP-CCR 缓弯用冻结原预测器复算同一控制序列。预测停稳航向误差 "
                  f"{profile['predicted_terminal_yaw_error_rad']:.3f} rad，略低于 0.15 rad 阈值。"
                  f"实际停稳航向误差 {profile['actual_settled_yaw_error_rad']:.3f} rad，位置条件已满足。"
                  "原配置在精确执行完登记序列后结束，没有在线重规划。"]
    if (OUT / "CONTINUATION_READBACK.json").is_file():
        lines += ["", "DWA 东侧记录已推送，首次 GitHub 读取返回 EOF。用原记录单独恢复读回与 Release 核验，随后接续尚未运行的任务。"]
    lines += ["", "RPP 和 MPPI 接收同一冻结路线。DWA 和 RP-CCR 按各自的规划角色生成命令。"
              "结果可用于这两条路况上的端到端对照。正式任务新增为 0，旧报告分母保持。", ""]
    if evidence:
        plot(tasks, rows)
        lines += ["实线为正常控制轨迹，短虚线为停车段，空心圆为停稳位置。目标周围的虚线圈只表示位置容差。", "",
                  "![实跑轨迹](figures/v2322_static_paired_paths.png)", ""]
    REPORT.write_text("\n".join(lines))
    (OUT / "SUMMARY.json").write_text(json.dumps({
        "counts": counts, "actual_native": actual, "replay_native": replay,
        "verified_releases": len(verified), "reclaimed_allocated_bytes": reclaimed,
        "new_formal_tasks": 0, "mppi_turn_diagnosis": diagnosis,
        "rpccr_turn_diagnosis": profile, "rows": rows,
    }, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
