"""Archive the conditional East result and retain the frozen comparison."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PRIOR_PAPER = RUNS / "v2791_static_opening_paper_readout"
AUDIT = RUNS / "v2794_east_correction_causal_audit"
WAVE = "phase-v2795-east-static-correction-paper"
AUDIT_WAVE = "phase-v2794-east-correction-causal-audit"
WORK = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORK / "MANUSCRIPT.md"
INVENTORY = WORK / "STATIC_OPENING_PAIRS_REPRODUCIBILITY_20261207.md"
FIGURE = WORK / "figures/static_offset_opening_pairs.svg"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def draw():
    unit = WAVE + "-figure"
    ctl = ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    proc = Path(f"/proc/{pid}/stat")
    identity = ""
    if pid.isdecimal() and proc.is_file():
        ticks = proc.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {ticks} {boot}\n"
    owner = OUT / "OWNED_CHILD"
    with owner.open("x") as stream:
        stream.write(identity)
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "figure.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    figure = OUT / "drive/OFFSET_OPENINGS.svg"
    assert ElementTree.parse(figure).getroot().tag.endswith("svg")
    return figure, console, owner


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", AUDIT_WAVE]).returncode == 0:
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(AUDIT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    prior, screen, physical, audited = (helper.receipt(w + "-" + label) for w, label in (
        ("phase-v2791-static-opening-paper-readout", "readout"), ("phase-v2792-static-shared-terminal-screen", "readout"),
        ("phase-v2793-east-static-forward-correction", "readout"), (AUDIT_WAVE, "audit")))
    input_file = PRIOR_PAPER / "INPUTS.json"
    verify(base, indexer, token, prior, [PAPER, FIGURE, INVENTORY, input_file])
    saved = AUDIT / "drive/RESULT.json"
    note = WORK / "EAST_STATIC_FORWARD_CORRECTION_20261207.md"
    verify(base, indexer, token, audited, [saved, note, saved.with_name("CAUSAL_AUDIT.json"), saved.with_name("TRAJECTORY_AUDIT.json")])
    row = base.read(saved)
    assert row["passed"] and row["original_disposition"] == "technical_censor" and row["reconstructed_native"] == 13600
    before = PAPER.read_text()
    original_inventory = INVENTORY.read_text()
    marker = "## 7. Discussion"
    assert before.count(marker) == 1 and "### 6.15" in before and note.name not in before
    claim = ("The separate east terminal follow-up screened the same twelve arcs at both audited near-goal nonarrivals. "
             "The screen selected a 160-step forward correction for RP-CCR, while none of the RPP predictions met the "
             "strict pose gate. Reproducing the 11,240-step RP-CCR prefix and executing the selected arc with a full "
             f"brake produced an independently audited {row['audited_classification'].replace('_', ' ')} at "
             f"{row['terminal_distance_m']:.3f} m and {row['terminal_heading_rad']:.3f} rad. The combined 13,600-step "
             "record replayed exactly. The initial causal audit failed at an import, and the saved-tape audit "
             "completed the causal check. The original four-map outcomes and the technical censor remain in their "
             f"ledgers. [East terminal correction and audit]({note.name})\n\n")
    table = ["", "## Conditional east forward correction", "", "| Scope | Git | Independent Release |", "|---|---|---|"]
    for label, receipt in (("Shared terminal screen", screen), ("Measured tape and original audit import failure", physical),
                           ("Completed independent causal audit", audited)):
        a = base.read(receipt)
        table.append(f"| {label} | `{a['git_readback']['commit'][:9]}` | [Verified archive]({a['release']}) |")
    table += ["", "Use the same east static reset and the exact 11,240-step prefix, the verified 160-step forward arc "
              "and the original 2,200-step terminal brake. Keep the separate development continuation and the original incomplete audit record.", ""]

    once = OUT / "QUEUE.once"
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir()
    svg, console, owner = draw()
    assert PAPER.read_text() == before and INVENTORY.read_text() == original_inventory
    updated = ((PAPER, before.replace(marker, claim + marker).encode()),
               (INVENTORY, (original_inventory + "\n".join(table)).encode()), (FIGURE, svg.read_bytes()))
    for path, content in updated:
        draft = OUT / (path.name + ".next")
        record.save(draft, content)
        draft.replace(path)
    record.save(result, record.transport.encoded({"passed": True, "observed_east_correction": row["audited_classification"],
                                                   "static_comparison_slots_unchanged": 16, "new_vehicle_steps": 0}))
    closure = helper.publish(base, "readout", OUT, [once, owner, console, prior, screen, physical, audited, note,
                                                     PAPER, INVENTORY, FIGURE, *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "render.py"))])
    verify(base, indexer, token, closure, [result, PAPER, INVENTORY, FIGURE])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
