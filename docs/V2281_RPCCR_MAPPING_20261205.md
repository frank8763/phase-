# V2281 RP-CCR 实时输出映射准入

RP-CCR 原先在 V2281 只有完整停车和重放证据，缺少实时输出映射。新的隔离适配器位于 `experiments/v2281_strong_common_comparison/rpccr_bridge.py`。

适配器逐包消费当前 body、前轮转向位置/速度、控制器记忆和 32-ray 传感器摘要。它调用 RP-CCR 原始有限规划与安全检查，返回车辆入口需要的 `[speed, yaw_rate]` 控制对。它不读取旧轨迹、不恢复历史状态，也不把有限进展源标为严格到达。

本次准入结果为 12 次在线回包、2,212 条记录、2,200 步停车、重放通过、独审通过，最小实际净空 0.3037526539690334 m。该能力证据已由 `RPCCR_MAPPING_CLOSURE.json` 闭合，且不计入正式任务到达率。

正式队列中 `common_01`–`common_12` 已各自产生 12 次在线回包、2,212 条完整记录、精确重放和独立审计，十二项均为 `TECHNICAL_CENSOR`，没有严格到达。`common_09`–`common_12` 的声明起点 `[4.0, -1.9]` 均已在新入口真实绑定，初始净空为 0.2749998927 m。V2281 独立入口修复了“已有有限进展候选仍被 wall cap 覆盖”的分支顺序错误，未改变安全边界、任务几何或动作集合。

原始 `common_09`–`common_12` 入口失败证据仍保留在各自目录。修复后的正式记录位于 `formal/RP-CCR/common_0{9,10,11,12}_patched_01`。四项均完成了 2,200 步停车、精确重放和独立审计，但严格到达仍为 false，论文中继续按技术删失统计。

最小回归命令为 `python -B experiments/v2281_strong_common_comparison/test_rpccr_search_cap.py`。它验证修复后的搜索在同一 `common_09` 起点返回 `ORIGINAL_PYTHON_FINITE_PROGRESS_SOURCE_NOT_ARRIVAL`，净空仍高于原门槛，并明确保留 `functional_goal_source=false`。
