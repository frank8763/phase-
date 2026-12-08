"""Open the full read-back ledger after the closed-layout barrier and analyze it once."""

import os

from registration import ROOT, OUT, G3_FINAL, inputs, layout_blocks, read, save
from experiments.v2856_confirmation_analysis_dry_run.analysis import analyze


def materialize(ready):
    assert ready["registrations_closed"] == 560
    planned = layout_blocks("held_out")
    assert [row["layout_id"] for row in ready["layouts"]] == [row["layout_id"] for row in planned]
    heldout = {}
    for ordinal, (sealed, block) in enumerate(zip(ready["layouts"], planned, strict=True)):
        closure = OUT / f'{sealed["layout_id"]}_CLOSURE.json'
        assert inputs.digest(closure.read_bytes()) == sealed["sha256"]
        arms = inputs.read(closure)["sealed_arms"]
        assert [item["assignment_id"] for item in arms] == block["assignment_ids"]
        for index, arm in enumerate(arms):
            key = arm["assignment_id"]
            scope = ROOT / arm["scope"]
            assert scope == ROOT / f"runs/v2905_confirmation_heldout_arm_{ordinal * 14 + index + 1:04d}"
            escrow = scope / "ESCROW"
            receipt = escrow / "REMOTE_CLOSURE.json"
            assert inputs.digest(receipt.read_bytes()) == arm["receipt_sha256"]
            proof = inputs.read(receipt)
            assert proof["assignment_id"] == key and proof["draft"] is True
            assert proof["verified_members"] > 0 and proof["verified_blocks"] > 0
            terminal = escrow / "TERMINAL_READBACK.json"
            assert inputs.digest(terminal.read_bytes()) == proof["terminal_sha256"]
            row = inputs.read(terminal)
            assert row["assignment_id"] == key and key not in heldout
            heldout[key] = row
    assert len(heldout) == 560
    return heldout


def user_summary(result):
    available = result["confirmatory_tests_performed"]
    content = ["# V2852 独立留出结果", ""]
    if available:
        content += ["| 基线 | RP-CCR 胜／负／平布局 | 平均严格停车到达率差（百分点） | 同时区间（百分点） | Holm 校正 p | 达到预注册优势条件 |",
                    "|---|---:|---:|---:|---:|---|"]
    else:
        content += [f'320 个主动态分配中有 {result["unknown_primary_arms"]} 个结果缺失，按预注册规则停用整组三项检验。以下仅报告完整配对的描述性差值与全布局识别界限。', "",
                    "| 基线 | 完整配对布局 | 描述性差值（百分点） | 全布局识别界限（百分点） |",
                    "|---|---:|---:|---:|"]
    for baseline, row in result["primary"].items():
        mean = row["mean_among_complete_pairs"]
        effect = f"{mean * 100:+.2f}" if mean is not None else "无完整配对"
        if available:
            lo, hi = row["mean_percentile_intervals"]["bonferroni"]
            won = "是" if row["directional_criterion_met"] else "否"
            content.append(f'| {baseline} | {row["wins"]}／{row["losses"]}／{row["ties"]} | {effect} | '
                           f'[{lo * 100:+.2f}, {hi * 100:+.2f}] | {row["p_holm_adjusted"]:.5g} | {won} |')
        else:
            lo, hi = row["all_layout_identification_bounds"]
            content.append(f'| {baseline} | {row["complete_paired_layouts"]} | {effect} | '
                           f'[{lo * 100:+.2f}, {hi * 100:+.2f}] |')
    if available:
        practical = [name for name, row in result["primary"].items() if row["practical_mean_criterion_met"]]
        content += ["", "同时区间下界达到 15 个百分点的对照为 " + ("、".join(practical) if practical else "无") + "。"]
    return "\n".join(content) + "\n"


def main():
    assert os.sched_getaffinity(0) == {6}
    inputs.verify_design()
    unlock = OUT / "ALL_LAYOUTS_CLOSED.json"
    ready = inputs.read(unlock)
    frozen = inputs.read(OUT / "SOURCE_READBACK.json")
    for filename, expected in frozen["files"].items():
        assert inputs.digest((ROOT / filename).read_bytes()) == expected, filename
    readiness = inputs.read(OUT / "G3_ENTRY_GATE.json")
    assert readiness["frozen_snapshot_sha256"] == inputs.digest(G3_FINAL.read_bytes())
    heldout = materialize(ready)
    completed = inputs.read(G3_FINAL)["rows"]
    outcomes = {row["assignment_id"]: row for row in completed}
    assert len(outcomes) == 112 and not (outcomes.keys() & heldout.keys())
    outcomes.update(heldout)
    registered = read("ASSIGNMENTS.json")["assignments"]
    assert len(outcomes) == len(registered) == 672
    rows = [outcomes[arm["assignment_id"]] for arm in registered]
    result = analyze(read("REGISTRATION.json")["layouts"], read("TASKS.json")["tasks"],
                     registered, rows, read("ANALYSIS_PLAN.json"))
    output = OUT / "FINAL"
    output.mkdir(exist_ok=True)
    for name, content in (("ANALYSIS.json", inputs.encode(result)), ("READOUT.md", user_summary(result).encode()),
                          ("OUTCOME_LEDGER.json", inputs.encode(rows))):
        path = output / name
        if path.exists():
            assert path.read_bytes() == content
        else:
            with path.open("xb") as stream:
                stream.write(content)
    marker = output / "RESULT.json"
    value = {"status": "FINAL_REGISTERED_ANALYSIS_COMPLETE",
             "closed_layouts": 40, "heldout_registrations": 560, "development_registrations": 112,
             "all_layouts_closed_sha256": inputs.digest(unlock.read_bytes()),
             "analysis_sha256": inputs.digest((output / "ANALYSIS.json").read_bytes()),
             "readout_sha256": inputs.digest((output / "READOUT.md").read_bytes())}
    if marker.exists():
        assert inputs.read(marker) == value
    else:
        save(marker, value)


if __name__ == "__main__":
    main()
