# V2324–V2327 八米全局静态验证

复用原 WEST_EAST 起点 (-4, -2) 至目标 (4, -2)，首尾距 8.0 m，公共路线长 8.416 m。所有对照在同一已知场地，按实测跨越 x=0、停稳位姿和安全门分开计数。

V2323 原 RP-CCR 与航向储备版均停在目标前 4.915 m。V2324 在与原版数值完全一致的 4,400 步后，从实测停稳状态重新规划。新计划含 1,000 步倒车，完整停车预测净空通过，前进命令域拒绝。

V2323 的 RPP 完整到达。DWA 第 16,238 步触发原净空门，实测净空 0.149525 m。含失败步完整数值重放误差 0，原运行没有完整停车，继续保留中止。MPPI 作为原批未执行项保留。

V2325 首次接线在第 5 步之后拒绝了生产端真实前轮目标。V2326 改用同一生产分配器进行预测，六个固定实录输入的最大误差 0。原命令与同曲率减速在八米任务起点无法保持预测停车净空。V2327 固定加入一半、四分之一及零曲率候选，四个方法共用同一个监督器、命令域和公开路线。

起点 RP-CCR 参考原命令的完整停车下界为 0.242672 m。第一个合格候选为 [0.08, 0.0]，预测门槛保持 0.243534 m。

| 轮次 | 方法 | 结果 | 正常步 | 跨中心步 | 终距 m | 航向误差 rad | 最小净空 m | 候选替换次数 | 归档 |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 2323 | REFERENCE | 到达 | 10485 | 5373 | 0.198 | 0.012 | 0.262 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-reference-20261205) |
| 2323 | RP-CCR | 未到达 | 4400 | — | 4.915 | 0.424 | 0.250 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rp-ccr-20261205) |
| 2323 | RP-CCR-MARGIN | 未到达 | 4400 | — | 4.915 | 0.424 | 0.250 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rp-ccr-margin-20261205) |
| 2323 | RPP | 到达 | 8670 | 4316 | 0.198 | 0.029 | 0.256 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rpp-20261205) |
| 2323 | DWA | 技术删失 | 16238 | — | — | — | — | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-dwa-20261205) |
| 2323 | MPPI | 未执行 | — | — | — | — | — | — | — |
| 2324 | RP-CCR-RENEWAL | 安全或命令域拒绝 | 4400 | — | 4.915 | 0.424 | 0.250 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2324-west-east-full-renewal-20261205) |
| 2325 | RP-CCR-GUIDED | 技术删失 | 5 | — | — | — | — | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2325-west-east-rp-ccr-guided-20261205) |
| 2326 | RP-CCR-GUIDED | 安全或命令域拒绝 | 0 | — | 8.000 | 0.000 | 0.315 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2326-west-east-rp-ccr-guided-20261205) |
| 2326 | RPP | 安全或命令域拒绝 | 0 | — | 8.000 | 0.000 | 0.315 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2326-west-east-rpp-20261205) |
| 2326 | DWA | 安全或命令域拒绝 | 0 | — | 8.000 | 0.000 | 0.315 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2326-west-east-dwa-20261205) |
| 2326 | MPPI | 安全或命令域拒绝 | 5 | — | 8.000 | 0.000 | 0.315 | — | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2326-west-east-mppi-20261205) |
| 2327 | RP-CCR-GUIDED | 安全或命令域拒绝 | 10 | — | 7.992 | 0.002 | 0.312 | 1 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2327-west-east-rp-ccr-guided-20261205) |
| 2327 | RPP | 安全或命令域拒绝 | 10 | — | 7.992 | 0.002 | 0.312 | 1 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2327-west-east-rpp-20261205) |
| 2327 | DWA | 安全或命令域拒绝 | 95 | — | 7.983 | 0.000 | 0.277 | 1 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2327-west-east-dwa-20261205) |
| 2327 | MPPI | 安全或命令域拒绝 | 85 | — | 7.982 | 0.004 | 0.277 | 1 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2327-west-east-mppi-20261205) |

完整停车与原独审闭合 13 项，共 61,160 实际原生步与 61,160 精确重放步。另核验了 DWA 16,238 步的原安全中止证据。共 15 个独立远端归档实际回读，清理临时传输副本 102.75 MiB。

结论适用于这条八米已暴露路线和声明的整套配置。实际到达与安全拒绝分别统计。RP-CCR 引导原型基于公开路线和当前车辆状态，原规划器结果在表格保留。正式及动态新增为零。

![全局静态配对轨迹](figures/v2327_global_static_curvature_paths.png)
