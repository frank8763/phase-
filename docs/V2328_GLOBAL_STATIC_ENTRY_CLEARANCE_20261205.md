# V2328 八米静态起点裕度对照

起点西端 y 由 −2.00 改为 −1.96 m，在 1.60 m 入口段衰减回原路线，原目标 (4, −2, 0) 保持。公共路径长 8.406 m，事前连续整车几何下界 0.276678 m。本轮四法共用真实配对、路线和同一五步加完整停车监督。

| 方法 | 实际结果 | 正常步 | 跨中心步 | 终距 m | 航向 rad | 实测最小净空 m | 替换命令 | 档案 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| REFERENCE | 到达 | 10475 | 5358 | 0.198 | 0.011 | 0.261 | — | [已实读](https://github.com/frank8763/phase-/releases/tag/phase-v2328-west-east-reference-20261205) |
| RP-CCR-GUIDED | 安全拒绝 | 9480 | 5358 | 0.910 | 0.345 | 0.289 | 0 | [已实读](https://github.com/frank8763/phase-/releases/tag/phase-v2328-west-east-rp-ccr-guided-20261205) |
| RPP | 安全拒绝 | 7695 | 4306 | 0.813 | 0.297 | 0.282 | 0 | [已实读](https://github.com/frank8763/phase-/releases/tag/phase-v2328-west-east-rpp-20261205) |
| DWA | 安全拒绝 | 15925 | 7004 | 0.152 | 0.232 | 0.264 | 0 | [已实读](https://github.com/frank8763/phase-/releases/tag/phase-v2328-west-east-dwa-20261205) |
| MPPI | 安全拒绝 | 9095 | — | 4.790 | 0.056 | 0.258 | 0 | [已实读](https://github.com/frank8763/phase-/releases/tag/phase-v2328-west-east-mppi-20261205) |

含参考的全链闭合 5 项，实际记录 63,670 步、精确重放 63,670 步。核验 5 个独立归档，移除 56.04 MiB 临时传输副本。

这是起点裕度干预下的同地图配对开发。V2323–V2327 原起点的结果单独保存。正式与动态任务新增均为零。

RP-CCR 引导原型在第 5,358 步跨过 x=0，实测行进 7.608 m。停前最后 6 条候选中最好的停车净空预测为 0.242523 m，低于原门 0.243534 m。对已执行的停车用独立保守矩形复算，最低净空 0.244997 m。

## 单次实测停车恢复

V2329 与 V2328 引导原型共有的前 9,480 实际控制步在状态、控制与 mocap 上逐值一致。第 9,530 步恢复，从第 9,480 步开始共停车 0.50 秒。恢复后执行 90 步前进，终距 0.867 m，航向误差 0.301 rad，最低实测净空 0.288 m。仍以停车预测拒绝结束。[原记录与附加审计](https://github.com/frank8763/phase-/releases/tag/phase-v2329-west-east-recover-20261205)

![八米静态入口裕度对照轨迹](figures/v2328_full_static_entry_paths.png)
