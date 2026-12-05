# V2303 四算法静态窄通道实跑 · 2026-12-05

两条 V2292 窄通道均已有实际参考到达。本轮冻结相同任务，四方法静态配对各两项。
同场景统一物理模型、全积分初态、首帧因果测距、命令域、5,000 正常步上限和 2,200 步停车。
RPP 与 MPPI 接收同一冻结路线。DWA 和 RP-CCR 使用其已声明的规划角色。

| 场景 | 方法 | 结果 | 正常步 | 停车步 | 终距 m | 航向误差 rad | 最小净空 m | 结束原因 | 远端归档 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 纵墙北侧 | RPP | 技术删失 | — | — | — | — | — | Environment variable 'AMENT_PREFIX_PATH' is not set or empty | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-north-of-vertical-partition-rpp-20261205) |
| 纵墙北侧 | DWA | 到达 | 4775 | 2200 | 0.201 | 0.046 | 0.285 | POSE_STOP_TRIGGER | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-north-of-vertical-partition-dwa-20261205) |
| 纵墙北侧 | MPPI | 到达 | 3210 | 2200 | 0.192 | 0.006 | 0.331 | POSE_STOP_TRIGGER | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-north-of-vertical-partition-mppi-20261205) |
| 纵墙北侧 | RP-CCR | 到达 | 2825 | 2200 | 0.344 | 0.011 | 0.278 | RPCCR_PROFILE_CADENCE_OR_END | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-north-of-vertical-partition-rp-ccr-20261205) |
| 横墙东侧 | RPP | 到达 | 1945 | 2200 | 0.196 | 0.013 | 0.267 | POSE_STOP_TRIGGER | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-east-of-horizontal-partition-short-rpp-20261205) |
| 横墙东侧 | DWA | 到达 | 3720 | 2200 | 0.190 | 0.008 | 0.266 | POSE_STOP_TRIGGER | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-east-of-horizontal-partition-short-dwa-20261205) |
| 横墙东侧 | MPPI | 到达 | 2480 | 2200 | 0.193 | 0.024 | 0.279 | POSE_STOP_TRIGGER | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-east-of-horizontal-partition-short-mppi-20261205) |
| 横墙东侧 | RP-CCR | 拒绝 | 0 | 2200 | 1.900 | 0.000 | 0.309 | STATIC_ROOT_BELOW_ORIGINAL_PREDICTED_CLEARANCE_BEFORE_SEARCH | [已核验](https://github.com/frank8763/phase-/releases/tag/phase-v2303-east-of-horizontal-partition-short-rp-ccr-20261205) |

成功采用停稳后 0.45 m 位置、0.15 rad 航向、0.03 m/s 平动上限及全程原安全门。
配对到达与拒绝用于证据完备的暴露开发条件。统计独立任务表现需另冻结确认集。
新增正式任务为 0。原 V2281 及动态横穿候选计数保持原样。

RP-CCR 横墙东侧的原始接口状态为 ANALYTICAL_SEARCH_CAP，展开计数为零。使用同一冻结二进制回算，起点的保守车身包络净空为 0.241506 m，低于该方法原有的 0.243534 m 预测入口门，因此在搜索前拒绝。该项随后实际停车 2,200 步，重放和独审均通过。诊断为零物理步。

首项 RPP 的 ROS 插件入口缺少 AMENT_PREFIX_PATH，0 步即失败，原技术删失保留。
未执行项使用已验证的 V2291 ROS 环境。已启动的 DWA 全程继续运行。
北侧恢复首次源回读因环境回执缺少 Git blob 退出。补齐既有回执并实际回读后才发起车辆。

## V2304 单独的 RPP 环境恢复见证

纵墙北侧 RPP 在相同模型、全积分初态、首帧和算法下到达。正常 2,450 步，停车 2,200 步，终距 0.192 m，最低净空 0.282 m。完整精确重放、配对检查和独审均通过。 [核验归档](https://github.com/frank8763/phase-/releases/tag/phase-v2304-rpp-narrow-north-recovery-20261205)

共核验九项独立归档。全记录与精确重放各 39,005 物理步，各适用独审均通过，坏接触为零。回收 57.2 MiB 已核验临时传输副本。仿真在 Phase CPU2 串行，CPU5 负责传输，保持 Stage 资源隔离。
