"""Freeze, run and close each remaining Phase dynamic G2 slot in the registered order."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
CODE = ROOT / "experiments"
sys.path.insert(0, str(ROOT))
from experiments.v2854_confirmation_input_adapter import inputs
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport
from experiments.v2858_confirmation_g2_entry import launch

SCOPE = RUNS / HERE.name
ANCHOR = RUNS / "v2872_confirmation_g2_d101_dynamic_rpccr"
ANCHOR_TAG = "phase-v2872-confirmation-g2-d101-dynamic-rpccr-20261208"
ARMS = (
    (2874, "D101", "RPP"),
    (2875, "D101", "RP-CCR-AXIS"),
    (2876, "D101", "DWA"),
    (2877, "D101", "MPPI"),
    (2878, "D301", "RP-CCR-AXIS"),
    (2879, "D301", "RP-CCR"),
    (2880, "D301", "MPPI"),
    (2881, "D301", "RPP"),
    (2882, "D301", "DWA"),
)
EXTRA_SOURCE = (
    "v2307_causal_crossing/policy.py", "v2310_crossing_persistent_axis/axis.py",
    "v2315_adaptive_crossing/adaptive.py", "v2320_range_quantized_crossing/screen.py",
    "v2331_dynamic_axis_ablation/gates.py", "v2357_crossing_a_paired_commitment/run.py",
    "v2382_shifted_crossing_pairs/run.py", "v2854_confirmation_input_adapter/check.py",
)


def claim_paths(version, layout, method):
    slug = {"RP-CCR": "rpccr", "RP-CCR-AXIS": "axis"}.get(method, method.lower())
    stem = f"v{version}_confirmation_g2_{layout.lower()}_dynamic_{slug}"
    tag = f"phase-{stem.replace('_', '-')}-20261208"
    return CODE / stem, RUNS / stem, tag


def save(path, value):
    with path.open("xb") as stream:
        stream.write(inputs.encode(value))


def receipt(tag):
    return RUNS / f"{tag}-transport/REMOTE_CLOSURE.json"


def verify_terminal(out, tag):
    closed = inputs.read(receipt(tag))
    result = out / "drive/RESULT.json"
    assert closed["git_readback"]["files"][str(result.relative_to(ROOT))] == inputs.digest(result.read_bytes())
    assert closed["verified_members"] > 0
    assert inputs.read(out / "QUEUE_EXIT")["return_code"] == 0
    value = inputs.read(result)
    assert value["passed"] and value["formal_assignments"] == 0
    return value


def materialize_grid(out, layout_id):
    layout, = [row for row in inputs.read(inputs.DESIGN / "REGISTRATION.json")["layouts"]
               if row["layout_id"] == layout_id]
    witness, = [row for row in inputs.read(RUNS / "v2854_confirmation_input_adapter/GEOMETRY.json")["results"]["layouts"]
                if row["layout_id"] == layout_id]
    # The original CPU4 raster writer is read on its own lane.
    command = ["/usr/bin/taskset", "-c", "4", sys.executable, "-B", str(HERE / "grid.py"),
               layout_id, str(out)]
    subprocess.run(command, cwd=ROOT, check=True, timeout=30)
    grid = out / "INPUTS/drive/PUBLIC_STATIC_GRID.json"
    assert inputs.digest(grid.read_bytes()) == witness["grid_sha256"]
    assert layout["split"] == "development"
    return grid


def prepare(base, record):
    assert not (SCOPE / "SOURCES_READY.json").exists()
    SCOPE.mkdir(exist_ok=True)
    previous = inputs.read(ANCHOR / "SOURCE_READBACK.json")["files"]
    files = [*sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md"]
    files.extend(CODE / name for name in EXTRA_SOURCE)
    payload = dict(previous)
    paths_by_arm = []
    for version, layout, method in ARMS:
        code, out, tag = claim_paths(version, layout, method)
        assert not (out / "QUEUE.once").exists() and not receipt(tag).exists()
        assert code.is_dir()
        out.mkdir(exist_ok=True)
        arm = [code / "check.py"]
        if method in ("RPP", "MPPI"):
            arm.append(materialize_grid(out, layout))
        files.extend(arm)
        paths_by_arm.append((out, arm))
    for path in files:
        payload[str(path.relative_to(ROOT))] = inputs.digest(path.read_bytes())
    for name, digest in payload.items():
        assert inputs.digest((ROOT / name).read_bytes()) == digest, name
    binding = SCOPE / "SOURCE_BINDING.json"
    save(binding, {"files": payload, "arms": ARMS})
    with base.locks():
        record.sync([*files, binding], "Freeze the remaining paired Phase dynamic G2 capabilities")
        proof = record.readback([*files, binding])
        for out, arm in paths_by_arm:
            save(out / "SOURCE_READBACK.json", {"files": payload, "git": proof})
        save(SCOPE / "SOURCES_READY.json", {"commit": proof["commit"], "arms": len(ARMS)})


def append_gate(base, version, out, method):
    gate = ROOT / "REVIEW_PENDING"
    with base.locks():
        raw = gate.read_text()
        assert "V2872" in raw and f"V{version} claims " not in raw
        assert not (out / "QUEUE.once").exists()
        with gate.open("a") as stream:
            stream.write(f"\nV{version} claims one unused V2852 dynamic G2 capability for {method} under the "
                         "V2873 protocol, isolated Phase CPU2 and both locks. Preserve the frozen fixture and "
                         "contract, restore this gate at exit, and use zero formal assignments.\n")


def run_arm(base, record, arm, index):
    version, layout, method = arm
    code, out, tag = claim_paths(*arm)
    if receipt(tag).exists():
        return verify_terminal(out, tag)
    assert (out / "SOURCE_READBACK.json").is_file()
    assert not (out / "QUEUE.once").exists()
    if index:
        _, previous, previous_tag = claim_paths(*ARMS[index - 1])
        verify_terminal(previous, previous_tag)
    else:
        verify_terminal(ANCHOR, ANCHOR_TAG)
    charged = 3360 + (index + 1) * 240
    assert charged <= 43200
    append_gate(base, version, out, method)
    launch.HERE, launch.OUT, launch.UNIT = code, out, tag.removesuffix("-20261208")
    status = launch.main()
    result_path = out / "drive/RESULT.json"
    failed = out / "drive/FAILURE.json"
    result = inputs.read(result_path if result_path.exists() else failed)
    passed = status == 0 and result.get("passed") is True
    checkpoint = out / "CHECKPOINT.json"
    save(checkpoint, {"status": "G2_METHOD_CAPABILITY_PASSED" if passed else "G2_BLOCKED",
                      "g2_capability_passed": 9 + index + int(passed),
                      "g2_budget_seconds_charged": charged, "formal_v2852_unexecuted": 672,
                      "v2850_unexecuted": 96, "result": result})
    status_doc = ROOT / "RESEARCH_STATUS.md"
    with status_doc.open("a") as stream:
        stream.write(f"\nV{version} {layout} 动态 {method} G2 "
                     f"{'通过' if passed else '未通过'}，累计 {9 + index + int(passed)}/18。"
                     f"实际结果和边界见 runs/{out.name}/CHECKPOINT.json。正式 672 项未执行。\n")
    evidence = sorted((out / "drive").glob("*.json"))
    evidence += [out / name for name in ("SOURCE_READBACK.json", "QUEUE.once", "QUEUE_EXIT",
                 "OWNED_CHILD", "PRIOR_REVIEW_GATE", "SERVICE.console", "CHECKPOINT.json") if (out / name).is_file()]
    evidence += [code / "check.py", HERE / "PROTOCOL.md"]
    with base.locks():
        record.sync([*evidence, status_doc, ROOT / "REVIEW_PENDING"], f"Close Phase dynamic G2 V{version}")
        record.archive(out, tag, extra=evidence)
    if not passed:
        raise RuntimeError(f"Dynamic capability blocked at V{version}: {result.get('status', result.get('type'))}")
    verify_terminal(out, tag)
    print(json.dumps({"version": version, "passed": 10 + index, "layout": layout,
                      "method": method, "release_id": inputs.read(receipt(tag))["release_id"]}), flush=True)
    return result


def main():
    assert os.sched_getaffinity(0) == {5}
    base, record = transport()
    verify_terminal(ANCHOR, ANCHOR_TAG)
    tasks = inputs.read(inputs.DESIGN / "TASKS.json")["tasks"]
    assert {layout: next(row["method_order"] for row in tasks if row["task_id"] == f"{layout}_dynamic_A")
            for layout in ("D101", "D301")} == {
                "D101": ["RP-CCR"] + [method for _, layout, method in ARMS if layout == "D101"],
                "D301": [method for _, layout, method in ARMS if layout == "D301"],
            }
    if not (SCOPE / "SOURCES_READY.json").is_file():
        prepare(base, record)
    deadline = time.monotonic() + 9000
    for index, arm in enumerate(ARMS):
        assert time.monotonic() + 900 <= deadline
        run_arm(base, record, arm, index)
    save(SCOPE / "CHECKPOINT.json", {"status": "G2_PASSED", "capabilities_passed": 18,
         "formal_development_unexecuted": 112, "held_out_unexecuted": 560,
         "next": "G3 development-only closed-loop runner and frozen development blocks"})


if __name__ == "__main__":
    main()
