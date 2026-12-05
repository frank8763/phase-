"""Check pairing and remote evidence, then report the frozen eight assignments."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2303_narrow_four_methods"
METHODS = ("RPP", "DWA", "MPPI", "RP-CCR")
TASK_NAMES = {
    "north_of_vertical_partition": "纵墙北侧",
    "east_of_horizontal_partition_short": "横墙东侧",
}
LABELS = {
    "ARRIVAL": "到达",
    "REFUSAL": "拒绝",
    "NON_ARRIVAL": "未到达",
    "TECHNICAL_CENSOR": "技术删失",
    "UNEXECUTED": "未执行",
}


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_trial(task, method, output, tag):
    scope = output / task / method / "drive"
    closure = ROOT / "runs" / f"{tag}-transport/REMOTE_CLOSURE.json"
    row = {"task": task, "method": method}
    if not scope.parent.exists():
        return dict(row, category="UNEXECUTED")
    if closure.is_file():
        proof = read(closure)
        assert proof["verified_blocks"] > 0 and proof["verified_members"] > 0
        assert proof["archive_sha256"] and proof["index_sha256"]
        row.update(remote=proof["release"], remote_id=proof["release_id"],
                   reclaimed_bytes=proof["reclaimed_allocated_bytes"])
        for path in sorted(scope.glob("*.json")):
            expected = proof["git_readback"]["files"].get(str(path.relative_to(ROOT)))
            if expected is not None:
                assert sha(path) == expected, path
    failure = scope / "FAILURE.json"
    if failure.is_file():
        data = read(failure)
        return dict(row, category="TECHNICAL_CENSOR", native=data.get("actual_native"),
                    recorded=data.get("recorded_native"), reason=data.get("error") or data.get("stage"))
    terminal = scope / "RESULT.json"
    if not terminal.is_file():
        return dict(row, category="TECHNICAL_CENSOR", reason="MISSING_TERMINAL_RECORD")
    result = read(terminal)
    assert result["method"] == method and result["task"] == task and not result["formal_task"]
    audit_names = ("PAIR_AUDIT", "TRACE_AUDIT", "INDEPENDENT_AUDIT", "REPLAY")
    audits = {name: read(scope / f"{name}.json")["passed"]
              for name in audit_names if (scope / f"{name}.json").is_file()}
    metrics = dict(
        native=result["actual_native"], recorded=result["fully_recorded_native"],
        normal=result["normal_native"], stop=result["stop_native"],
        final_distance=result["goal_distance_m"], heading_error=result["heading_error_rad"],
        minimum_clearance=result["minimum_actual_clearance_m"], bad_contacts=result["bad_contacts"],
        stop_speed=result["final_translation_speed_m_s"], audits=audits,
    )
    if len(audits) < len(audit_names) or not all(audits.values()) or not closure.exists():
        return dict(row, **metrics, category="TECHNICAL_CENSOR", reason="INCOMPLETE_VERIFIED_EVIDENCE")
    assert result["stop_native"] == 2200 and result["final_stop_complete"]
    assert metrics["native"] == metrics["recorded"] == metrics["normal"] + metrics["stop"]
    assert 0 <= metrics["normal"] <= 5000
    assert metrics["bad_contacts"] == 0 and metrics["minimum_clearance"] >= .15 - 1e-8
    replay = read(scope / "REPLAY.json")
    assert replay["replay_native"] == metrics["native"]
    assert replay["maximum_qpos_qvel_ctrl_mocap_error"] <= 1e-8
    assert replay["contact_mismatched_ticks"] == 0
    termination = result["termination"]
    if result["development_pose_arrival"]:
        assert metrics["final_distance"] <= .45 and metrics["heading_error"] <= .15 and metrics["stop_speed"] <= .03
        category = "ARRIVAL"
    elif termination in ("NORMAL_HORIZON", "RPCCR_PROFILE_CADENCE_OR_END"):
        category = "NON_ARRIVAL"
    elif "WALL_EXCEPTION" in termination:
        category = "TECHNICAL_CENSOR"
    elif ("REFUS" in termination or termination.startswith("RPCCR_LIVE_PROFILE_REJECTED")
          or termination in ("COMMON_COMMAND_DOMAIN_REFUSAL", "PREDICTED_COLLISION_RECOVERY_LIMIT")):
        category = "REFUSAL"
    else:
        category = "TECHNICAL_CENSOR"
    if method == "RP-CCR" and termination == "RPCCR_LIVE_PROFILE_REJECTED:ANALYTICAL_SEARCH_CAP":
        diagnosis = read(OUT / "RPCCR_EAST_ROOT_AUDIT.json")
        assert diagnosis["expanded"] == 0 and metrics["normal"] == 0
        reason = diagnosis["actual_cause"]
    else:
        reason = termination
    return dict(row, **metrics, category=category, reason=reason,
                original_termination=termination, replayed=replay["replay_native"])


def make_report(rows, recovery):
    lines = [
        "# V2303 四算法静态窄通道实跑 · 2026-12-05",
        "",
        "两条 V2292 窄通道均已有实际参考到达。本轮冻结相同任务，四方法静态配对各两项。",
        "同场景统一物理模型、全积分初态、首帧因果测距、命令域、5,000 正常步上限和 2,200 步停车。",
        "RPP 与 MPPI 接收同一冻结路线。DWA 和 RP-CCR 使用其已声明的规划角色。",
        "",
        "| 场景 | 方法 | 结果 | 正常步 | 停车步 | 终距 m | 航向误差 rad | 最小净空 m | 结束原因 | 远端归档 |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        numbers = [f"{row[k]:.3f}" if k in row else "—"
                   for k in ("final_distance", "heading_error", "minimum_clearance")]
        remote = f"[已核验]({row['remote']})" if "remote" in row else "—"
        why = (row.get("reason") or "—").replace("|", "／").replace("\n", " ")
        lines.append(
            f"| {TASK_NAMES[row['task']]} | {row['method']} | {LABELS[row['category']]} | "
            f"{row.get('normal', '—')} | {row.get('stop', '—')} | {' | '.join(numbers)} | {why} | {remote} |"
        )
    lines.extend([
        "",
        "成功采用停稳后 0.45 m 位置、0.15 rad 航向、0.03 m/s 平动上限及全程原安全门。",
        "配对到达与拒绝用于证据完备的暴露开发条件。统计独立任务表现需另冻结确认集。",
        "新增正式任务为 0。原 V2281 及动态横穿候选计数保持原样。",
        "",
        "RP-CCR 横墙东侧的原始接口状态为 ANALYTICAL_SEARCH_CAP，展开计数为零。"
        "使用同一冻结二进制回算，起点的保守车身包络净空为 0.241506 m，"
        "低于该方法原有的 0.243534 m 预测入口门，因此在搜索前拒绝。"
        "该项随后实际停车 2,200 步，重放和独审均通过。诊断为零物理步。",
        "",
        "首项 RPP 的 ROS 插件入口缺少 AMENT_PREFIX_PATH，0 步即失败，原技术删失保留。",
        "未执行项使用已验证的 V2291 ROS 环境。已启动的 DWA 全程继续运行。",
        "北侧恢复首次源回读因环境回执缺少 Git blob 退出。补齐既有回执并实际回读后才发起车辆。",
        "",
        "## V2304 单独的 RPP 环境恢复见证",
        "",
    ])
    if recovery["category"] == "ARRIVAL":
        lines.append(
            f"纵墙北侧 RPP 在相同模型、全积分初态、首帧和算法下到达。"
            f"正常 {recovery['normal']:,} 步，停车 {recovery['stop']:,} 步，"
            f"终距 {recovery['final_distance']:.3f} m，最低净空 {recovery['minimum_clearance']:.3f} m。"
            f"完整精确重放、配对检查和独审均通过。 [核验归档]({recovery['remote']})"
        )
    else:
        lines.append(f"环境恢复结果为{LABELS[recovery['category']]}，"
                     f"实跑 {recovery.get('native', '未知')} 步。")
    return "\n".join(lines) + "\n"


def main():
    assert os.sched_getaffinity(0) == {5}
    tasks = read(OUT / "TASKS.json")["tasks"]
    assert tuple(tasks) == tuple(TASK_NAMES)
    rows = [check_trial(task, method, OUT,
                        f"phase-v2303-{task.replace('_','-')}-{method.lower()}-20261205")
            for task in tasks for method in METHODS]
    recovery = check_trial("north_of_vertical_partition", "RPP",
                           ROOT / "runs/v2304_narrow_rpp_entry_recovery",
                           "phase-v2304-rpp-narrow-north-recovery-20261205")
    counts = {method: dict(Counter(row["category"] for row in rows if row["method"] == method))
              for method in METHODS}
    summary = {
        "planned": len(rows), "formal_new": 0, "dynamic_new": 0,
        "methods_with_actual_native": sum(any(
            (row.get("native") or 0) > 0 and row["method"] == method for row in rows
        ) for method in METHODS),
        "terminal_archives_verified": sum("remote" in row for row in rows),
        "reclaimed_allocated_bytes": sum(row.get("reclaimed_bytes", 0) for row in rows),
        "totals": dict(Counter(row["category"] for row in rows)), "counts": counts, "rows": rows,
        "independent_entry_recovery": recovery,
    }
    with (OUT / "SUMMARY.json").open("x") as stream:
        json.dump(summary, stream, allow_nan=False, indent=2)
        stream.write("\n")
    report = ROOT / "docs/V2303_NARROW_FOUR_METHODS_20261205.md"
    with report.open("x") as stream:
        stream.write(make_report(rows, recovery))


if __name__ == "__main__":
    main()
