# Phase 新比较协议首轮开发结果 · 2026-12-05

本轮验证开阔运动和两条窄通道的参考可行性。4/4 参考到达，8 项开阔候选测试中 5 项达到开发位姿判据。12 项的完整停车、精确重放与两项独审均通过，坏接触均为零。

| 任务 | 方法 | 到达 | 正常步 | 停车步 | 终距 m | 航向误差 rad | 最小净空 m | 收尾 | 远端 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 开阔直行 | REFERENCE | 是 | 1820 | 2200 | 0.188 | 0.003 | 0.251 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-straight-reference-20261205) |
| 开阔直行 | RPP | 是 | 1785 | 2200 | 0.195 | 0.019 | 0.249 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-straight-rpp-20261205) |
| 开阔直行 | MPPI | 是 | 2140 | 2200 | 0.193 | 0.015 | 0.262 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-straight-mppi-20261205) |
| 开阔直行 | DWA | 是 | 2515 | 2200 | 0.192 | 0.029 | 0.254 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-straight-dwa-20261205) |
| 开阔直行 | RP-CCR | 是 | 1825 | 2200 | 0.346 | 0.027 | 0.250 | 动作段结束后停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-straight-rp-ccr-20261205) |
| 开阔缓转 | REFERENCE | 是 | 1830 | 2200 | 0.190 | 0.064 | 0.269 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-turn-reference-20261205) |
| 开阔缓转 | RPP | 是 | 1685 | 2200 | 0.194 | 0.083 | 0.271 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-turn-rpp-20261205) |
| 开阔缓转 | MPPI | 否 | 4000 | 2200 | 0.658 | 0.603 | 0.262 | 时限后停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-turn-mppi-20261205) |
| 开阔缓转 | DWA | 否 | 370 | 2200 | 1.529 | 0.660 | 0.260 | 共同曲率门拒绝后停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-turn-dwa-20261205) |
| 开阔缓转 | RP-CCR | 否 | 1250 | 2200 | 0.818 | 0.640 | 0.257 | 共同曲率门拒绝后停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2291-open-turn-rp-ccr-20261205) |
| 纵墙北侧通道 | REFERENCE | 是 | 2815 | 2200 | 0.191 | 0.005 | 0.281 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2292-north-of-vertical-partition-20261205) |
| 横墙东侧短通道 | REFERENCE | 是 | 2195 | 2200 | 0.188 | 0.008 | 0.266 | 位姿触发停车 | [归档](https://github.com/frank8763/phase-/releases/tag/phase-v2292-east-of-horizontal-partition-short-20261205) |

RP-CCR 直行在既定动作序列结束后停车，终点仍满足本轮封存位姿判据。DWA 和 RP-CCR 的缓转被共同曲率上限拦截，拒绝指令未下发。两者均完成停车及完整证据链。MPPI 缓转跑满时限，终距 0.658 m、航向误差 0.603 rad。

DWA 第 370 步的真实观测可精确复现拒绝指令。在搜索内部采用共同曲率上限 1/1.32 后，同帧选出合规角速度 0.00583217 rad/s，原值为 0.00757750 rad/s，速度仍为 0.01 m/s。RP-CCR 第 1250 步对应原离散目标转角 0.427221 rad，统一域限定为 0.426627 rad。新的 RP-CCR 候选需要同域生成并重新预测完整动作段。当前同帧核验没有新增车辆物理步。 [曲率离线核对](/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runs/v2293_curvature_alignment/AUDIT.json)

两条窄通道只执行参考可行性验证，暂未运行四候选。两项动态交会仍待冻结与参考资格。本轮是开发集，不增正式确认分母。开阔直行首个 RPP 工作组抽查有一个线程扩大亲和性，随后以 systemd 拒绝 sched_setaffinity；该早期 RPP 跑次不用于 CPU 时间排名。其余抽查车辆线程仅在 CPU2，调度与传输仅在 CPU5。

已核验每项远端归档及精确清理，累计完整记录与重放各 50,630 步，释放归档临时副本 75.3 MiB。
