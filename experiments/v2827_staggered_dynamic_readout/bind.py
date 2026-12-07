"""Bind the joined ledger and exact-prefix inputs to Git and Release."""
import os
from importlib.util import module_from_spec, spec_from_file_location
import subprocess

from readout import CONTINUED, EXP, ORIGINAL, OUT, RECOVERY, ROOT, TAPE_FILES, read


def main():
    assert os.sched_getaffinity(0) == {5}

    spec = spec_from_file_location("staggered_archive_helper", EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = helper.load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    closed = helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    base.record.transport.api = base.transport_api
    token = base.record.transport.run([str(base.record.transport.GH), "auth", "token"]).stdout.decode().strip()

    for path in (ORIGINAL, RECOVERY, CONTINUED):
        closed(path)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2826-staggered-dynamic-unused-slots"]).returncode != 0

    files, releases = {}, {}

    def bond(label, tag, paths, tapes=()):
        receipt = helper.receipt(tag)
        checked = verify(base, indexer, token, receipt, [*paths, *tapes], release_only=tapes)
        for name, digest in checked.items():
            assert files.setdefault(name, digest) == digest, name
        proof = read(receipt)
        releases[label] = {"commit": proof["git_readback"]["commit"], "id": proof["release_id"],
                           "url": proof["release"]}

    prior_arm = ORIGINAL / "positive-rp-ccr/drive"
    audits = ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
    prior_summary = ORIGINAL / "SUMMARY/drive/RESULT.json"
    continuation = CONTINUED / "SUMMARY/drive/RESULT.json"
    recovery = RECOVERY / "drive"
    bond("V2824 original ledger", "phase-v2824-north-offset-dynamic-pair-summary",
         (prior_summary, ORIGINAL / "ASSIGNMENTS.json"))
    bond("V2824 positive RP-CCR tape", "phase-v2824-north-offset-dynamic-pair-positive-rp-ccr",
         [prior_arm / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "FAILURE.json", *audits[:2])],
         [prior_arm / "vehicle" / name for name in TAPE_FILES])
    bond("V2825 saved-tape audit", "phase-v2825-staggered-positive-audit-recovery-audit",
         [recovery / name for name in ("RESULT.json", "TRAJECTORY_AUDIT.json", "RECONSTRUCTED_DECISIONS.jsonl")])
    assert (prior_arm / "DECISIONS.jsonl").read_bytes() == (recovery / "RECONSTRUCTED_DECISIONS.jsonl").read_bytes()

    wave = "phase-v2826-staggered-dynamic-unused-slots"
    bond("V2826 continued ledger", wave + "-summary", (continuation,))
    ledger = read(continuation)
    assert ledger["read_only_positive_rp_ccr"] == read(recovery / "RESULT.json")
    for key, row in ledger["continued_slots"].items():
        status = row["classification"]
        if status == "unexecuted":
            assert not (CONTINUED / key).exists(), key
            continue
        drive = CONTINUED / key / "drive"
        paths = [drive / "FAILURE.json"] if status == "technical_censor" else [
            drive / name for name in ("RESULT.json", *audits)]
        tape = []
        if status != "technical_censor" and "rp-ccr" in key:
            paths += [drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")]
            tape = [drive / "vehicle" / name for name in TAPE_FILES]
        label = "V2826 " + key
        bond(label, wave + "-" + key, paths, tape)
        assert row["release_id"] == releases[label]["id"]
        if status != "technical_censor":
            assert all(row[name] == value for name, value in read(drive / "RESULT.json").items())

    OUT.mkdir(exist_ok=True)
    base.record.save(OUT / "INPUT_READBACK.json", base.record.transport.encoded({"files": files, "releases": releases}))


if __name__ == "__main__":
    main()
