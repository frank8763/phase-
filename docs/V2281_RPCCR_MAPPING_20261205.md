# V2281 RP-CCR 实时输出映射准入

RP-CCR 原先在 V2281 只有完整停车和重放证据，缺少实时输出映射。新的隔离适配器位于 `experiments/v2281_strong_common_comparison/rpccr_bridge.py`。

适配器逐包消费当前 body、前轮转向位置/速度、控制器记忆和 32-ray 传感器摘要。它调用 RP-CCR 原始有限规划与安全检查，返回车辆入口需要的 `[speed, yaw_rate]` 控制对。它不读取旧轨迹、不恢复历史状态，也不把有限进展源标为严格到达。

本次准入结果为 12 次在线回包、2,212 条记录、2,200 步停车、重放通过、独审通过，最小实际净空 0.3037526539690334 m。该能力证据已由 `RPCCR_MAPPING_CLOSURE.json` 闭合，且不计入正式任务到达率。

正式队列中 `common_01`–`common_08` 已各自产生 12 次在线回包、2,212 条完整记录、精确重放和独立审计，八项均为 `TECHNICAL_CENSOR`，没有严格到达。`common_09`–`common_12` 的声明起点 `[4.0, -1.9]` 均已在新入口真实绑定，初始净空为 0.2749998927 m。四项固定安全边界下的分析搜索均触发有界 wall cap，最佳目标距离均停在 4.7647216929 m 附近，没有物理步或求解回包，因此四项均保留为 `TECHNICAL_ENTRY_FAILURE`。

`common_09` 的三次重试证据保留在 `formal/RP-CCR/common_09_entry_failure_01`、`common_09_entry_failure_02` 和 `common_09_entry_failure_03`。`common_10`–`common_12` 的独立入口证据保留在各自目录的 `ENTRY_FAILURE.json`。重试没有降低安全阈值、改变任务几何或把有限进展源冒充到达。
