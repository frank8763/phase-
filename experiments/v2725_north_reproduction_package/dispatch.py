"""Verify two existing paper archives and publish the reproduction package."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from verify_archive import verify


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2725-north-reproduction-package"
FIGURE_WAVE = "phase-v2724-north-mid-restored-figure"
DOC = ROOT / "docs/paper_ras/working_20261126/NORTH_REPRODUCIBILITY_20261207.md"
PAPER = DOC.with_name("MANUSCRIPT.md")
PARENTS = (
    ("phase-v2718-north-admission-paper", RUNS / "v2718_north_admission_paper/drive/RESULT.json"),
    (FIGURE_WAVE, RUNS / "v2724_north_mid_restored_figure/drive/RESULT.json"),
)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", FIGURE_WAVE]).returncode == 0:
        time.sleep(10)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    closed = helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PARENTS[-1][1].parents[1])
    record = base.record
    retry = helper.load(EXP / "v2722_north_mid_transport_resume/restore.py").retry_asset_upload
    retry(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record.transport.api = base.transport_api

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    files = [HERE / n for n in ("PROTOCOL.md", "dispatch.py", "verify_archive.py")]
    files.extend((once, DOC, ROOT / "requirements-runtime.txt"))
    claims = ROOT / "docs/PHASE_NORTH_COMMITMENT_SENSITIVITY_20261207.md"
    joined = RUNS / "v2722_north_mid_transport_resume/SUMMARY/drive/RESULT.json"
    for path, wave in ((claims, "phase-v2723-north-commitment-continuation-paper-readout"),
                       (joined, "phase-v2722-north-mid-transport-resume-summary")):
        closure = helper.receipt(wave)
        binder.bound_git(base, path, closure)
        files.extend((path, closure))

    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    verified = []
    with TemporaryDirectory(prefix="readback-", dir=OUT) as temp:
        for wave, result in PARENTS:
            proof = helper.receipt(wave + "-readout")
            receipt = binder.bound_git(base, result, proof)
            release = base.transport_api(f"{record.API}/releases/{receipt['release_id']}")
            assert release["html_url"] == receipt["release"]
            assets = {item["name"]: item for item in release["assets"] if item["state"] == "uploaded"}
            paths = [Path(temp) / name for name in ("ROUND.INDEX.json", "ROUND.tar.gz")]
            for path in paths:
                path.write_bytes(record.get_bytes(assets[path.name], token))
            verified.append(verify(proof, *paths))
            files.extend((proof, result))

    drive = OUT / "drive"
    drive.mkdir()
    result = drive / "RESULT.json"
    record.save(result, record.transport.encoded({
        "verified_archives": verified, "new_physical_steps": 0, "outside_host_restore_attempted": False,
    }))
    text = PAPER.read_text()
    marker = "## References"
    assert text.count(marker) == 1 and DOC.name not in text
    PAPER.write_text(text.replace(marker, f"[North dynamic archive verification and reproduction]({DOC.name})\n\n{marker}"))
    proof = helper.publish(base, "readout", OUT, [*files, PAPER])
    for path in (result, DOC, HERE / "verify_archive.py", PAPER):
        binder.bound_git(base, path, proof)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
