# Phase 增量档案恢复

这个分支在 2026 年 12 月 15 日的恢复工具上增加了 12 月 27 日的增量索引。仓库主分支保持原样。增量覆盖 V3418 至 V3731 范围内的研究源码、协议、审查与运行记录，排除另线的 q3 专用目录。原始数据和未发表材料保存在同一仓库的未发布 Release 中，读取需要相应 GitHub 权限。

文件目录记录 79,130 个普通文件、1,655 份本范围内的相对链接关系和 793 个其他依赖。按内容去重后，各原路径、权限和 SHA-256 分别保留。只依据这些档案不能推断新的到达率或独立泛化能力。

在该分支的干净检出中，使用 Python 3.10 以上版本、GNU timeout、zstd 和已登录的 GitHub CLI。脚本只读取指定的 GitHub 附件，先检查完整下载的字节数与 SHA-256，再逐项验证内容。可先列出目录，或只校验一个文件，不写入实验结果。

~~~bash
T=tools/phase_archive_20261227
python3 -B "$T/restore.py" list runs/v3731_readback
python3 -B "$T/restore.py" verify runs/v3731_readback/REPORT.zh.md
~~~

按需恢复指定目录。建议先使用独立的空目录。相同内容跳过，已有不同内容会导致停止。恢复目录内的链接时也会取回它所指向的已核实文件。不会修改归档的原始文件，也不会启动实验。

~~~bash
python3 -B "$T/restore.py" restore runs/v3731_readback --dest runs/recovered
python3 -B "$T/restore.py" restore experiments/v3731_encounter_release runs/v3731_encounter_release --dest runs/recovered
python3 -B "$T/restore.py" restore @v3731-inputs --dest runs/recovered
~~~

最后一条命令读取 V3731 冻结清单所引用的依赖。它不提供系统 Python 环境，也不授予重新执行已关闭批次的许可。更早的快照见 [12 月 15 日恢复说明](../retrospective_20261215/README.md)。如草稿无法访问，请先核对当前 GitHub 账户和仓库权限。

## English

This branch adds an authenticated, on-demand recovery tool to the previous Phase archive branch. The unpublished release contains source, protocols and research records, including negative and incomplete results. The public recovery tool verifies both archive and member hashes. It refuses conflicting destination files. The archive is for provenance and does not establish new experimental results.
