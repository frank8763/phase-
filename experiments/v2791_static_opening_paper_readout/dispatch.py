"""Verify the static ledgers, render Figure 16 and archive the revised draft."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time
from xml.etree import ElementTree


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2791-static-opening-paper-readout"
SHORTER_WAVE = "phase-v2790-static-shorter-entry-recovery"
LONGER_WAVE = "phase-v2787-registered-static-opening-pairs"
SHORTER = RUNS / "v2790_static_shorter_entry_recovery"
LONGER = RUNS / "v2787_registered_static_opening_pairs"
TITLES = {"south_opening_positive_offset": "South opening", "west_opening_negative_offset": "West opening",
          "north_opening_positive_offset": "North opening", "east_opening_negative_offset": "East opening"}
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")
WORK = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORK / "MANUSCRIPT.md"
INVENTORY = WORK / "STATIC_OPENING_PAIRS_REPRODUCIBILITY_20261207.md"
FIGURE = WORK / "figures/static_offset_opening_pairs.svg"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for_ledger():
    deadline = time.monotonic() + 46800
    unit = SHORTER_WAVE + ".service"
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0:
        if time.monotonic() >= deadline:
            raise TimeoutError("The registered shorter static queue has not closed")
        time.sleep(10)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SHORTER, LONGER):
        closed(scope)


def render_figure():
    unit = WAVE + "-figure"
    ctl = ["systemctl", "--user"]
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    owner = OUT / "OWNED_CHILD"
    identity = ""
    if pid.isdecimal() and stat.is_file():
        ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {ticks} {boot}\n"
    with owner.open("x") as stream:
        stream.write(identity)
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "figure.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    svg = OUT / "drive/OFFSET_OPENINGS.svg"
    root = ElementTree.parse(svg).getroot()
    assert root.tag.endswith("svg") and "Stopped distance to goal (m)" in svg.read_text()
    return svg, console, owner


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_ledger()
    import paper

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    archive_sources = []
    archives = {}

    def bind(label, receipt, paths):
        verify(base, indexer, token, receipt, paths)
        proof = base.read(receipt)
        archives[label] = {"commit": proof["git_readback"]["commit"], "release": proof["release"]}
        archive_sources.append(receipt)

    prior = RUNS / "phase-v2786-west-mppi-causal-paper-readout-20261207-transport/REMOTE_CLOSURE.json"
    bind("Prior verified manuscript", prior, [PAPER])
    original = PAPER.read_bytes()
    data = {"archives": archives}
    for group, scope, wave, title in (("longer", LONGER, LONGER_WAVE, "Original bank"),
                                       ("shorter", SHORTER, SHORTER_WAVE, "1,600-step cap")):
        ledger = scope / "SUMMARY/drive/RESULT.json"
        bind(title + " ledger", helper.receipt(wave + "-summary"), [ledger])
        archive_sources.append(ledger)
        values = base.read(ledger)
        assert values["static_development_slots"] == 16 and values["new_formal_assignments"] == 0
        rows = values["layouts"]
        assert set(rows) == set(TITLES) and all(set(mapping) == set(METHODS) for mapping in rows.values())
        data[group] = rows
        for case, name in TITLES.items():
            for method in METHODS:
                entry = rows[case][method]
                status = entry["classification"]
                assert status in paper.LABELS
                if status == "unexecuted":
                    continue
                tag = f"{wave}-{case.split('_', 1)[0]}-{method.lower()}"
                drive = scope / case / method.lower() / "drive"
                if status == "technical_censor" and not (drive / "RESULT.json").is_file():
                    paths = [drive / "FAILURE.json"]
                else:
                    paths = [drive / (n + ".json") for n in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
                receipt = helper.receipt(tag)
                bind(f"{title}, {name.lower()}, {method}", receipt, paths)
                assert entry["release_id"] == base.read(receipt)["release_id"]
                if status in paper.AUDITED:
                    assert all(entry[key] == value for key, value in base.read(paths[0]).items())
                    assert all(base.read(path)["passed"] for path in paths[1:])
                    assert entry["replay_error"] == entry["bad_contacts"] == 0 and entry["stop_native"] == 2200
                    assert base.read(paths[1])["replay_native"] == entry["physical_steps"]
                    assert base.read(paths[3])["minimum_physical_reserve_m"] >= 0

    diag = RUNS / "v2788_static_dwa_reserve_diagnosis/drive/RESULT.json"
    bind("Original-bank DWA reserve diagnosis", helper.receipt("phase-v2788-static-dwa-reserve-diagnosis-readout"), [diag])
    bind("Shorter-bank setup failure", helper.receipt(SHORTER_WAVE + "-original-entry"), [SHORTER / "ENTRY_FAILURE/drive/FAILURE.json"])
    assert not FIGURE.exists() and not INVENTORY.exists()
    once, inputs = OUT / "QUEUE.once", OUT / "INPUTS.json"
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded(data))
    result = OUT / "drive/RESULT.json"
    result.parent.mkdir()
    svg, console, owner = render_figure()
    manuscript = original.decode()
    marker = "## 7. Discussion"
    assert manuscript.count(marker) == 1 and "### 6.15" not in manuscript and PAPER.read_bytes() == original
    revised = manuscript.replace(marker, paper.render(data) + "\n" + marker)
    revised = revised.replace("Sections 6.8–6.14", "Sections 6.8–6.15", 1)
    record.save(FIGURE, svg.read_bytes())
    record.save(INVENTORY, paper.inventory(data).encode())
    draft = OUT / "MANUSCRIPT.next"
    record.save(draft, revised.encode())
    draft.replace(PAPER)
    record.save(result, record.transport.encoded({"longer": paper.counts(data["longer"]), "shorter": paper.counts(data["shorter"]),
                                                   "paired_shorter": paper.contrasts(data["shorter"]), "new_vehicle_steps": 0,
                                                   "new_formal_assignments": 0}))
    sources = [*archive_sources, once, inputs, console, owner, PAPER, FIGURE, INVENTORY,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "render.py", "paper.py"))]
    closure = helper.publish(base, "readout", OUT, sources)
    verify(base, indexer, token, closure, [result, PAPER, FIGURE, INVENTORY])


if __name__ == "__main__":
    sys.modules["dispatch"] = sys.modules["__main__"]
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
