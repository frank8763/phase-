# V2330 双方向八米静态整程对照

两方向共享地图、终段对齐原则、模型、完整停车证书与实际安全门。每个方向先运行参考车，四个候选配对模型、全态及首帧测距。参考车用于验证物理可行性；四候选使用同一个预测停车监督。终段触发半径 0.34 m，停稳判据仍为 0.45 m、0.15 rad 和 0.03 m/s。

八个候选实际到达 3，安全拒绝 5，未到达 0，技术删失 0，未执行 0。含参考共十项，实际记录与精确重放均为 126,360 步。十份 Release 均实际回读。清理已验证的临时传输副本 111.38 MiB。

| 路线 | 方法 | 实际结果 | 正常步 | 跨中央步 | 终距 m | 航向 rad | 实测最低净空 m | 归档 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| west_east_aligned | REFERENCE | 到达 | 10420 | 5358 | 0.338 | 0.101 | 0.309 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-reference-20261206) |
| west_east_aligned | RP-CCR-GUIDED | 到达 | 10420 | 5358 | 0.338 | 0.101 | 0.309 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-rp-ccr-guided-20261206) |
| west_east_aligned | RPP | 到达 | 8540 | 4306 | 0.339 | 0.041 | 0.310 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-rpp-20261206) |
| west_east_aligned | DWA | 到达 | 14050 | 7004 | 0.331 | 0.138 | 0.300 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-dwa-20261206) |
| west_east_aligned | MPPI | 安全拒绝 | 9400 | — | 4.769 | 0.013 | 0.254 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-west-east-aligned-mppi-20261206) |
| east_west_aligned | REFERENCE | 到达 | 10595 | 5337 | 0.050 | 0.137 | 0.189 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-reference-20261206) |
| east_west_aligned | RP-CCR-GUIDED | 安全拒绝 | 9680 | 5337 | 0.789 | 0.486 | 0.279 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-rp-ccr-guided-20261206) |
| east_west_aligned | RPP | 安全拒绝 | 7780 | 4283 | 0.775 | 0.457 | 0.283 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-rpp-20261206) |
| east_west_aligned | DWA | 安全拒绝 | 15865 | 6487 | 0.248 | 0.242 | 0.264 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-dwa-20261206) |
| east_west_aligned | MPPI | 安全拒绝 | 7610 | — | 4.785 | 0.025 | 0.257 | [实读回](https://github.com/frank8763/phase-/releases/tag/phase-v2330-east-west-aligned-mppi-20261206) |

反向参考车虽可实际停稳到达，固定保守矩形沿其已执行轨迹的最低净空只有 0.157 m，低于共同预测门 0.243534 m。反向候选的停止结果说明当前路径与该预测停车合同存在末段冲突。此项几何复算只量度已测轨迹，另有各方法自身的预测拒绝原始日志。

两方向属于同一已知地图的开发。实测支持方向相关可行性与风险门行为，论文总体优势仍需独立路线和动态消融。

![两条八米静态实跑路线](figures/v2330_terminal_alignment_two_directions.png)
