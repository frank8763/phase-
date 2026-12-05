# V2323 West–East 全局静态配对开发

原起点 (-4, -2)，原目标 (4, -2)，直线距离 **8.0 m**。公开引导路线长 8.416 m，由西向东穿过中央缺口。五个候选包含两版 RP-CCR 和三个对照方法。参考加候选共六个登记分支。

| 方法 | 到达结果 | 正常步 | 停车步 | 最东 x (m) | 终距 m | 航向误差 rad | 最小净空 m | 归档 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| REFERENCE | 到达 | 10485 | 2200 | 3.908 | 0.198 | 0.012 | 0.262 | [实读核验](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-reference-20261205) |
| RP-CCR | 未到达 | 4400 | 2200 | -0.905 | 4.915 | 0.424 | 0.250 | [实读核验](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rp-ccr-20261205) |
| RP-CCR-MARGIN | 未到达 | 4400 | 2200 | -0.905 | 4.915 | 0.424 | 0.250 | [实读核验](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rp-ccr-margin-20261205) |
| RPP | 到达 | 8670 | 2200 | 3.891 | 0.198 | 0.029 | 0.256 | [实读核验](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-rpp-20261205) |
| DWA | 技术删失 | 16238（中止） | — | 4.319 | — | — | — | [实读核验](https://github.com/frank8763/phase-/releases/tag/phase-v2323-west-east-full-dwa-20261205) |
| MPPI | 未执行 | — | — | — | — | — | — | — |

全链闭合 4 项，物理记录 36,755 步、精确重放 36,755 步。已回读 5 个 Release，清理临时传输副本 48.74 MiB。

各分支结束原因

- REFERENCE 结束于 POSE_STOP_TRIGGER。
- RP-CCR 结束于 RPCCR_PROFILE_CADENCE_OR_END。
- RP-CCR-MARGIN 结束于 RPCCR_PROFILE_CADENCE_OR_END。
- RPP 结束于 POSE_STOP_TRIGGER。
- DWA 结束于 NATIVE_SAFETY_ANOMALY。
- MPPI 结束于 未启动。

RPP 与 MPPI 使用同一路线，DWA 使用该路线的公开中继点，两版 RP-CCR 基于当前状态和公开地图独立生成控制序列。该场景可检验全局覆盖与航向储备的配对差异，正式任务新增为 0。

实线为正常控制轨迹，短虚线为停车段，空心圆为停稳位置。

![全局静态轨迹](figures/v2323_west_east_full_paths.png)
