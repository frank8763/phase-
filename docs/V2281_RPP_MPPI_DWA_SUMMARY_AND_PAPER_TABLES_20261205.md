# V2281 RPP / MPPI / DWA 结果汇总与论文表图

## 任务分层

V2281 将严格整车到达作为主要科学终点。完整记录、精确重放、独立审计和远端 SHA 闭合属于证据质量指标。技术删失保留在分母中，不能当作算法拒绝，也不能当作成功。

## 12 项任务汇总

| 方法 | 正式任务数 | 严格到达 | 技术删失 | 入口失败 | 有效拒绝 | 未执行 | 完整记录/重放/独审 | 主要终点可比较 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| DWA | 12 | 0 | 12 | 0 | 0 | 0 | 8 | 否 |
| RPP | 12 | 0 | 12 | 0 | 0 | 0 | 8 | 否 |
| MPPI | 12 | 0 | 12 | 0 | 0 | 0 | 8 | 否 |
| RP-CCR | 8 | 0 | 8 | 1 | 0 | 3 | 8 | 否 |

DWA、RPP 和 MPPI 的 12 项均完成了 12 次在线求解、12 个正常控制步和 2,200 步完整停车，共 2,212 条记录。三种方法的任务记录均通过精确重放和独立审计，严格整车到达均为 0。复核发现 `common_09`–`common_12` 的记录使用了旧的 EAST_WEST 原点 `[4.0, -2.0]`，而锁定任务声明了 `[4.0, -1.9]`。这四项每种方法保留为绑定不匹配证据，不进入完整证据统计。RP-CCR 的 `common_01`–`common_08` 同样各有 12 次在线回包、2,212 条记录、精确重放和独立审计，八项均为技术删失。当前结果支持工程证据和失败边界的比较，不支持到达率优越性结论。

RP-CCR 的实时输出映射能力准入已经通过并远端闭合，能力任务本身不计入正式到达率。`common_09` 在声明起点绑定修复后仍因固定安全边界下的分析搜索触发 90 秒有界 wall cap 而失败，保留为技术入口删失。`common_10`–`common_12` 未执行。RP-CCR 的正式任务分母因此为 8，不能写成 0/12 成功，也不能把入口删失写成有效拒绝。

## 论文中可使用的比较

可以报告记录完整性、重放误差、接触错配、停车尾段和技术删失分布。可以把三路的严格到达结果报告为描述性结果，并明确共同任务池未形成一个至少两种方法都通过全部准入条件的独立 holdout 队列。

不能报告算法优越性、统计显著性、McNemar 检验、泛化能力或相同总工作量结论。所有严格到达均为 0，且任务分类均为技术删失。DWA 的开发队列与 RPP/MPPI 的 V2281 队列虽共享任务定义，但不能消除方法适配和技术删失带来的限制。

## 技术删失说明

- RPP `common_05` 首次入口因公共代价图窗口太小被控制器拒绝，第二次入口因并行临时运行时目录竞争失败。两个失败均保留为技术入口证据，修复后同一任务完成并计入唯一正式任务结果。
- MPPI `common_05` 首次入口因同一代价图窗口边界拒绝，修复后完成并计入唯一正式任务结果。
- 这些入口失败不会额外增加任务分母，也不会被改写成有效算法拒绝。

## 图表

- [V2281_STRONG_COMPARISON_ACCOUNTING.png](figures/V2281_STRONG_COMPARISON_ACCOUNTING.png)
- [V2281_STRONG_COMPARISON_ACCOUNTING.pdf](figures/V2281_STRONG_COMPARISON_ACCOUNTING.pdf)
- [V2281_FORMAL_TASK_TABLE.csv](../runs/v2281_strong_common_comparison/paper_tables/V2281_FORMAL_TASK_TABLE.csv)
- [V2281_METHOD_SUMMARY.json](../runs/v2281_strong_common_comparison/paper_tables/V2281_METHOD_SUMMARY.json)

图左侧展示严格到达、技术删失和未执行分母。图右侧展示完整证据、重放和独立审计闭合。`common_09` 的 RP-CCR 入口失败和其他方法的起点绑定不匹配保留在 CSV/JSON 中，图表没有把技术删失画成算法失败率，也没有把工程证据闭合误写为导航成功。

## 证据位置

- `runs/v2281_strong_common_comparison/paper_tables/V2281_PAPER_TABLES.md`
- `runs/v2281_strong_common_comparison/V2281_FORMAL_PROGRESS.json`
- `runs/v2281_strong_common_comparison/V2281_FORMAL_REMOTE_CLOSURE.json`
- `runs/v2281_strong_common_comparison/formal/{DWA,RPP,MPPI}/common_01` through `common_12`
- `runs/v2281_strong_common_comparison/capability/RP_CCR_attempt05/RESULT.json`
- `runs/v2281_strong_common_comparison/formal/RP-CCR/common_09_entry_failure_03/ENTRY_FAILURE.json`
