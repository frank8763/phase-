"""Summarize and publish the two previously registered dynamic phases."""
from datetime import datetime, timezone
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2336_matched_dynamic_readout"
ALT = ROOT / "runs/v2332_dynamic_alternate_phase"
DOCUMENT = ROOT / "docs/V2336_MATCHED_DYNAMIC_AXIS_MEMORY_20261206.md"
TAG = "phase-v2336-matched-dynamic-axis-memory-20261206"


def write_report(result):
    phases = {"pi_over_2": "π/2", "three_pi_over_2": "3π/2"}
    words = {"arrived": "到达", "safety_refusal": "安全拒绝", "nonarrival": "未到达",
             "technical_censor": "技术删失", "unexecuted": "未执行", "pending_verification": "待核验",
             "in_progress": "已开入口，终态缺失"}
    lines = ["# B 动态交会的固定轴记忆配对", "",
             "两组使用同一公开场景、完整初态、真实首帧、命令域、风险门和 2,200 步停车。"
             "唯一算法因素是是否将演员固定轴的位置区间与上一帧求交。两个相位使用同一张地图，"
             "3π/2 在首个动态候选实跑前登记。该波次新增正式任务 0。", "",
             "| 相位 | 方法 | 结局 | 正常步 | 停车步 | 终距 m | 续行 | 归档 |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | --- |"]
    for phase, group in result["pairs"].items():
        items = ([group["reference"]] if group["reference"] else []) + group["arms"]
        for item in items:
            terminal = item["terminal"] or item["recorded"] or {}
            causal = item["causal_or_actor_audit"] or {}
            dist = terminal.get("goal_distance_m")
            distance = "—" if dist is None else f"{dist:.6f}"
            resumptions = len(causal["successful_resumptions"]) if "successful_resumptions" in causal else "—"
            proof = item["archive"]
            link = f"[实际回读]({proof['release']})" if proof else "—"
            lines.append(f"| {phases[phase]} | {item['method']} | {words[item['classification']]} | "
                         f"{terminal.get('normal_native', '—')} | {terminal.get('stop_native', '—')} | "
                         f"{distance} | {resumptions} | {link} |")
    lines.append("")
    for phase, group in result["pairs"].items():
        pair = group["paired"]
        if not pair:
            continue
        a, b = group["arms"]
        arrival = f"到达分别为 {int(pair['arrivals'][0])}/1 和 {int(pair['arrivals'][1])}/1。"
        lines.append(f"{phases[phase]} 配对从完整初态和首帧一致的车辆开始。{arrival}"
                     f"固定轴记忆版相对消融版的终距变化为 {pair['terminal_distance_memory_minus_ablation_m']:+.6f} m，"
                     f"续行变化为 {pair['resumptions_memory_minus_ablation']:+d} 次。"
                     f"两路实际最低净空分别为 {a['terminal']['minimum_actual_clearance_m']:.6f} m 和"
                     f" {b['terminal']['minimum_actual_clearance_m']:.6f} m。")
        commitment = pair["first_shared_origin_commitment_difference"]
        command = pair["first_command_difference"]
        if commitment and command and command["identical_native_prefix"] and command["identical_sensor_history"]:
            first, second = commitment
            lines.append(f"同一个因果输入上的第一次承诺差异发生在第 {first['native_tick']} 步，"
                         f"消融版下发 {first['selected']} {first['applied_native']} 步，"
                         f"记忆版下发 {second['selected']} {second['applied_native']} 步。"
                         f"第 {command['native_tick']} 步首次出现真实命令差异，此前数值全态、控制和测距一致。")
        lines.append("")
    lines.extend(["π/2 消融版保留原独立审核入口中止。完整记录、精确重放和接触独审均来自原运行，"
                  "因果审核随后在同一份实录上恢复，未重跑车辆。", "",
                  "同地图两相位给出条件内的配对机制证据。论文主张应限于实际证书变化、续行和到达记录。"])
    with DOCUMENT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def wait_alternate():
    for _ in range(220):
        if (ALT / "QUEUE_EXIT").is_file():
            break
        time.sleep(15)
    else:
        raise TimeoutError("Timed out waiting for the bounded alternate phase")


def main():
    assert os.sched_getaffinity(0) == {5}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume-before-upload", action="store_true")
    args = parser.parse_args()
    wait_alternate()
    drive = OUT / "drive"
    result = drive / "RESULT.json"
    attempt_log = OUT / "FIRST_PUBLISH_ATTEMPT.console"
    if args.resume_before_upload:
        assert (OUT / "PUBLISH.once").is_file() and result.is_file() and attempt_log.is_file()
        assert not (ROOT / "runs" / (TAG + "-transport")).exists()
        assert "No module named 'numpy'" in attempt_log.read_text()
    else:
        with (OUT / "PUBLISH.once").open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat() + "\n")
        drive.mkdir(exist_ok=False)
        subprocess.run(["taskset", "-c", "4", sys.executable, "-B", str(HERE / "compare.py"), str(result)],
                       cwd=ROOT, check=True, timeout=45)
    write_report(json.loads(result.read_text()))
    path = ROOT / "experiments/v2323_global_static_pair/dispatch.py"
    spec = importlib.util.spec_from_file_location("phase_v2336_verified_transport", path)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    extras = [DOCUMENT, HERE / "compare.py", HERE / "publish.py", ALT / "QUEUE_EXIT"]
    if attempt_log.is_file():
        extras.append(attempt_log)
    os.chdir(ROOT)

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Paired dynamic fixed-axis memory readout with unchanged vehicle evidence."
        return base.transport_api(route, value=value)

    with base.locks():
        record.transport.api = scoped
        record.sync([result, *extras], "Quantify the matched dynamic fixed-axis memory outcomes")
        record.archive(OUT, TAG, extra=extras)


if __name__ == "__main__":
    main()
