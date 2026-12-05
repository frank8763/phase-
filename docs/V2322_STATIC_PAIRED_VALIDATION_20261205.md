# V2322 两项真实静态配对验证

两条任务在同一已知静态地图。按预设整车几何顺序筛选，先跑实际参考，再按配对初态、模型和首帧因果测距检查四个方法。每项保留 2,200 步停车，按停稳位置、航向和速度三条件判定到达。

四候选共 8 项，到达 6，拒绝 0，未到达 2，技术删失 0，未执行 0。全链审核闭合 10 项（含参考），完整记录 45,495 步、精确重放 45,495 步。已实际核验 10 个远端归档，回收 64.40 MiB 临时传输副本。

| 场景 | 方法 | 结果 | 正常步 | 停车步 | 终距 m | 航向误差 rad | 最小净空 m | 终止原因 | 归档 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 横墙东侧偏移通道 | REFERENCE | 到达 | 1765 | 2200 | 0.193 | 0.018 | 0.333 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-east-passage-offset-reference-20261205) |
| 横墙东侧偏移通道 | RPP | 到达 | 1610 | 2200 | 0.198 | 0.036 | 0.333 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-east-passage-offset-rpp-20261205) |
| 横墙东侧偏移通道 | DWA | 到达 | 2655 | 2200 | 0.200 | 0.037 | 0.324 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-east-passage-offset-dwa-20261205) |
| 横墙东侧偏移通道 | MPPI | 到达 | 1965 | 2200 | 0.190 | 0.029 | 0.316 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-east-passage-offset-mppi-20261205) |
| 横墙东侧偏移通道 | RP-CCR | 到达 | 1825 | 2200 | 0.306 | 0.027 | 0.333 | RPCCR_PROFILE_CADENCE_OR_END | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-east-passage-offset-rp-ccr-20261205) |
| 西南缓弯 | REFERENCE | 到达 | 2080 | 2200 | 0.193 | 0.032 | 0.570 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-southwest-gentle-turn-reference-20261205) |
| 西南缓弯 | RPP | 到达 | 1865 | 2200 | 0.194 | 0.019 | 0.570 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-southwest-gentle-turn-rpp-20261205) |
| 西南缓弯 | DWA | 到达 | 2280 | 2200 | 0.193 | 0.115 | 0.570 | POSE_STOP_TRIGGER | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-southwest-gentle-turn-dwa-20261205) |
| 西南缓弯 | MPPI | 未到达 | 5000 | 2200 | 0.806 | 0.371 | 0.563 | NORMAL_HORIZON | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-southwest-gentle-turn-mppi-20261205) |
| 西南缓弯 | RP-CCR | 未到达 | 2450 | 2200 | 0.337 | 0.188 | 0.570 | RPCCR_PROFILE_CADENCE_OR_END | [已回读](https://github.com/frank8763/phase-/releases/tag/phase-v2322-southwest-gentle-turn-rp-ccr-20261205) |

全链闭合任务的最低实测净空 0.316419 m，异常接触 0，全状态、控制与 mocap 最大重放误差 0。

MPPI 缓弯最接近目标发生于第 3,082 步，目标距离 0.390 m，航向误差 0.336 rad，超过 0.15 rad 阈值。其后车辆继续前进，停稳时目标距离扩大到 0.806 m。正常段 1,000 条命令实际执行。

RP-CCR 缓弯用冻结原预测器复算同一控制序列。预测停稳航向误差 0.149 rad，略低于 0.15 rad 阈值。实际停稳航向误差 0.188 rad，位置条件已满足。原配置在精确执行完登记序列后结束，没有在线重规划。

DWA 东侧记录已推送，首次 GitHub 读取返回 EOF。用原记录单独恢复读回与 Release 核验，随后接续尚未运行的任务。

RPP 和 MPPI 接收同一冻结路线。DWA 和 RP-CCR 按各自的规划角色生成命令。结果可用于这两条路况上的端到端对照。正式任务新增为 0，旧报告分母保持。

实线为正常控制轨迹，短虚线为停车段，空心圆为停稳位置。目标周围的虚线圈只表示位置容差。

![实跑轨迹](figures/v2322_static_paired_paths.png)
