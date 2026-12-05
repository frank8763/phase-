"""Report the complete two-direction static study and its stopping margins."""
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2330_static_terminal_alignment"
REPORT = ROOT / "docs/V2330_STATIC_TERMINAL_ALIGNMENT_20261206.md"
FIGURE = ROOT / "docs/figures/v2330_terminal_alignment_two_directions.png"
COLORS = {"REFERENCE": "#6b7075", "RP-CCR-GUIDED": "#90386d",
          "RPP": "#b66c19", "DWA": "#1968a7", "MPPI": "#1b836b"}


def read(path):
    return json.loads(path.read_text())


def plot(rows, tasks):
    known = read(ROOT / "experiments/v855_renewal_worker/KNOWN_FIELD.json")
    fig, panels = plt.subplots(2, 1, figsize=(10, 7.7))
    for axis, (key, task) in zip(panels, tasks.items()):
        for x, y, a, b in known["known_rectangles"]:
            axis.add_patch(Rectangle((x-a, y-b), 2*a, 2*b, color="#dce0e3"))
        for x, y, r in known["known_circles"]:
            axis.add_patch(Circle((x, y), r, color="#dce0e3"))
        path = np.asarray(task["path"])
        centers = path[:, :2] + .3*np.column_stack((np.cos(path[:, 2]), np.sin(path[:, 2])))
        axis.plot(*centers.T, color="#8b9197", linestyle=":", label="Shared guide")
        for row in rows:
            if row["task"] != key or not row["result"]:
                continue
            method = row["method"]
            early = row["result"]["normal_native"]
            raw = OUT / key / method / "drive/vehicle/NATIVE_TRACE.npz"
            with np.load(raw, allow_pickle=False) as native:
                xy = np.vstack([task["start_xy"], native["qpos"][:, :2]])
            axis.plot(*xy[:early+1].T, color=COLORS[method], label=method, linewidth=1.5)
            axis.plot(*xy[early:].T, color=COLORS[method], linestyle="--", linewidth=1.1)
            mark = "o" if row["result"]["development_pose_arrival"] else "x"
            axis.scatter(*xy[-1], marker=mark, color=COLORS[method], s=25, zorder=5)
        axis.scatter(*task["start_xy"], marker="x", color="black", zorder=6)
        axis.scatter(*task["goal_xy"], marker="*", color="black", zorder=6)
        axis.add_patch(Circle(task["goal_xy"], .45, fill=False, linestyle=":", edgecolor="#93979c"))
        axis.set(xlim=(-4.95, 4.95), ylim=(-2.9, .52), xlabel="x (m)", ylabel="y (m)",
                 title=key.replace("_", " ").capitalize())
        axis.set_aspect("equal")
        axis.grid(alpha=.15)
    handles, names = panels[0].get_legend_handles_labels()
    fig.legend(handles, names, loc="lower center", ncol=3, frameon=False)
    fig.subplots_adjust(bottom=.16, hspace=.38)
    fig.savefig(FIGURE, dpi=180, bbox_inches="tight")
    plt.close(fig)


def main():
    assert (OUT / "QUEUE_EXIT").read_text().strip() == "0"
    checkpoint = read(OUT / "LATEST_CHECKPOINT.json")
    rows = checkpoint["static_assignments"]
    tasks = read(OUT / "TASKS.json")["tasks"]
    envelopes = {(x["task"], x["method"]): x for x in read(OUT / "STATIC_ENVELOPE_READOUT.json")["rows"]}
    assert len(rows) == len(envelopes) == 10
    assert all(x["archive"] and x["replay"]["passed"] and x["native_audit"]["passed"] for x in rows)
    counts = Counter(x["classification"] for x in rows if x["method"] != "REFERENCE")
    actual = sum(x["result"]["actual_native"] for x in rows)
    assert actual == sum(x["replay"]["replay_native"] for x in rows)
    reclaimed = sum(x["archive"]["reclaimed_allocated_bytes"] for x in rows)
    report = [
        "# V2330 双方向八米静态整程对照", "",
        "两方向共享地图、终段对齐原则、模型、完整停车证书与实际安全门。每个方向先运行参考车，四个候选配对模型、全态及首帧测距。"
        "参考车用于验证物理可行性；四候选使用同一个预测停车监督。终段触发半径 0.34 m，"
        "停稳判据仍为 0.45 m、0.15 rad 和 0.03 m/s。", "",
        f"八个候选实际到达 {counts['到达']}，安全拒绝 {counts['安全拒绝']}，"
        f"未到达 {counts['未到达']}，技术删失 {counts['技术删失']}，未执行 {counts['未执行']}。"
        f"含参考共十项，实际记录与精确重放均为 {actual:,} 步。十份 Release 均实际回读。"
        f"清理已验证的临时传输副本 {reclaimed/1024**2:.2f} MiB。", "",
        "| 路线 | 方法 | 实际结果 | 正常步 | 跨中央步 | 终距 m | 航向 rad | 实测最低净空 m | 归档 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        t = row["result"]
        e = envelopes[row["task"], row["method"]]
        link = f"[实读回]({row['archive']['release']})"
        fields = [row["task"], row["method"], row["classification"], str(t["normal_native"]),
                  str(e["first_crossing_x0_native"] or "—")]
        fields += [f"{t[k]:.3f}" for k in ("goal_distance_m", "heading_error_rad", "minimum_actual_clearance_m")]
        report.append("| " + " | ".join(fields + [link]) + " |")
    reference = envelopes["east_west_aligned", "REFERENCE"]
    report += ["", f"反向参考车虽可实际停稳到达，固定保守矩形沿其已执行轨迹的最低净空只有 "
               f"{reference['minimum_fixed_footprint_along_measured_trajectory_m']:.3f} m，"
               "低于共同预测门 0.243534 m。反向候选的停止结果说明当前路径与该预测停车合同存在末段冲突。"
               "此项几何复算只量度已测轨迹，另有各方法自身的预测拒绝原始日志。", "",
               "两方向属于同一已知地图的开发。实测支持方向相关可行性与风险门行为，论文总体优势仍需独立路线和动态消融。", "",
               "![两条八米静态实跑路线](figures/v2330_terminal_alignment_two_directions.png)", ""]
    REPORT.write_text("\n".join(report))
    plot(rows, tasks)
    data = {"candidate_counts": counts, "complete_recorded_and_replayed_native": actual,
            "verified_archives": len(rows), "reclaimed_allocated_bytes": reclaimed, "new_formal": 0,
            "report": str(REPORT.relative_to(ROOT)), "figure": str(FIGURE.relative_to(ROOT))}
    (OUT / "STATIC_REPORT_SUMMARY.json").write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
