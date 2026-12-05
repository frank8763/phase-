"""Publish this Phase diagnostic on its existing follow-up branch."""
import argparse
import base64
import fcntl
import io
import json
import os
from pathlib import Path
import sys
import tarfile
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2283_rpp_parameter_binding"

sys.path.insert(0, str(ROOT))
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import (
    asset_transfer, save, signature,
)
from experiments.manual_dec02_stop_archive.disk import get_bytes

HERE = Path(__file__).resolve().parent
PILOT = ROOT / "runs/v2282_paired_long_horizon/route_repair_common_02"
REF = "refs/heads/phase-v2281-rpccr-followup-20261205"
API = "repos/frank8763/phase-"
CODE = [HERE / name for name in ("PROTOCOL.md", "build.py", "run.py", "publish.py")]
CLOSURE_NAMES = ("RESULT.json", "FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                 "CAPABILITY_SUMMARY.json")
ARCHIVE = "ROUND.tar.gz"


def readback(paths):
    files = {}
    commit = transport.run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
    remote = transport.run(["git", "ls-remote", "--heads", "origin", REF], timeout=15)
    assert remote.stdout.decode().split() == [commit, REF]
    for path in sorted(set(paths)):
        relative = str(path.relative_to(ROOT))
        blob = transport.run(["git", "rev-parse", f"{commit}:{relative}"]).stdout.decode().strip()
        returned = transport.api(f"{API}/git/blobs/{blob}")
        data = base64.b64decode(returned["content"])
        assert returned["encoding"] == "base64" and returned["size"] == len(data)
        assert data == path.read_bytes(), relative
        files[relative] = transport.sha(data)
    return {"commit": commit, "files": files}


def sync(paths, message):
    paths = sorted(set(paths))
    assert not transport.run(["git", "diff", "--cached", "--name-only"]).stdout
    names = [str(path.relative_to(ROOT)) for path in paths]
    transport.run(["git", "add", "-f", "--", *names])
    staged = transport.run(["git", "diff", "--cached", "--name-only"]).stdout.decode().splitlines()
    assert staged and set(staged) <= set(names)
    transport.run(["git", "commit", "-m", message])
    transport.run(["git", "push", "origin", f"HEAD:{REF}"], timeout=60)


def source():
    proof = OUT / "SOURCE_READBACK.json"
    assert not proof.exists()
    source = CODE + [
        OUT / name for name in ("BUILD_RESULT.json", "rpp_bridge_registered.cpp",
                                "libphase_rpp_sync_registered.so", "REGRESSION_ORIGINAL.json",
                                "REGRESSION_REGISTERED.json")
    ]
    baseline = [PILOT / "drive" / name for name in CLOSURE_NAMES
                if (PILOT / "drive" / name).exists()]
    original = json.loads((PILOT / "SOURCE_READBACK.json").read_text())
    dependencies = json.loads((OUT / "BUILD_RESULT.json").read_text())["source_sha256"]
    for name, digest in {**original["files"], **dependencies}.items():
        assert transport.sha((ROOT / name).read_bytes()) == digest
    sync(source + baseline, "Repair the registered RPP parameter binding")
    paths = source + baseline + [ROOT / name for name in original["files"]]
    paths += [ROOT / name for name in dependencies if name.startswith("experiments/")]
    save(proof, transport.encoded(readback(paths)))


def members(scope):
    paths = list(CODE) if scope == OUT else []
    aliases = {}
    for base, directories, files in os.walk(scope, followlinks=False):
        for name in directories.copy():
            path = Path(base) / name
            if path.is_symlink():
                target = os.readlink(path)
                assert path.relative_to(scope).parts in (
                    ("entry", "vehicle", "paired", "assets", "meshes_fixed"),
                    ("drive", "vehicle", "paired", "assets", "meshes_fixed"),
                )
                assert target == "/home/linghu/catkin_ws/src/mk-mini/training/assets/mkmini_real/meshes_fixed"
                aliases["SOURCE_ALIAS_TEXTS/" + str(path.relative_to(ROOT))] = target.encode()
                directories.remove(name)
        if "cache" in directories:
            directories.remove("cache")
        for file in files:
            path = Path(base) / file
            assert path.is_file() and not path.is_symlink()
            paths.append(path)
    assert sum(path.stat().st_size for path in paths) <= 128 * 1024**2
    return {**aliases, **{str(path.relative_to(ROOT)): path.read_bytes() for path in paths}}


def archive(scope, tag, extra=()):
    terminal = scope / "drive"
    assert any((terminal / name).is_file() for name in CLOSURE_NAMES[:2])
    proof = ROOT / "runs" / f"{tag}-transport"
    proof.mkdir(exist_ok=True)
    assert not any(proof.iterdir())
    paths = [terminal / name for name in CLOSURE_NAMES if (terminal / name).is_file()]
    payload = members(scope)
    payload.update({str(path.relative_to(ROOT)): path.read_bytes() for path in extra})
    paths += list(extra)
    if scope == OUT:
        analysis = ROOT / "runs/v2284_rpp_refusal_analysis"
        diagnosis = ROOT / "experiments/v2284_rpp_refusal_analysis/diagnose.py"
        summary = ROOT / "docs/V2283_RPP_REFUSAL_20261205.md"
        checks = [analysis / name for name in ("SOLVER.json", "REPLAY.json")]
        paths += [HERE / "publish.py", diagnosis, summary, *checks]
        payload.update(members(analysis))
        payload.update({str(p.relative_to(ROOT)): p.read_bytes() for p in (diagnosis, summary)})
        sync(paths, "Record and replay the RPP range-induced refusal")
    git = readback(paths)
    transport.ARCHIVE = ARCHIVE
    archive, index = transport.package(payload)
    assets = {ARCHIVE: archive, "ROUND.INDEX.json": index}
    for name, raw in assets.items():
        save(proof / name, raw)
    originals = [signature(proof / name) for name in assets]
    release = transport.api(f"{API}/releases", value={
        "tag_name": tag, "target_commitish": git["commit"], "name": tag,
        "body": "Phase common_02 development diagnostic. Formal denominators are unchanged.",
    })
    save(proof / "RELEASE.json", transport.encoded({
        "id": release["id"], "url": release["html_url"], "tag": tag,
    }))
    token = transport.run([str(transport.GH), "auth", "token"]).stdout.decode().strip()
    returned = {}
    for name, raw in assets.items():
        url = release["upload_url"].split("{", 1)[0] + "?" + urlencode({"name": name})
        asset = json.loads(asset_transfer(url, source=proof / name))
        assert asset["name"] == name and asset["size"] == len(raw)
        returned[name] = get_bytes(asset, token, raw)
    actual = returned[ARCHIVE]
    bound = json.loads(returned["ROUND.INDEX.json"])
    assert len(actual) == bound["bytes"] and transport.sha(actual) == bound["sha256"]
    for row in bound["blocks"]:
        chunk = actual[row["offset"]:row["offset"] + row["bytes"]]
        assert len(chunk) == row["bytes"] and transport.sha(chunk) == row["sha256"]
    indexed = {row["name"]: row for row in bound["members"]}
    with tarfile.open(fileobj=io.BytesIO(actual), mode="r:gz") as tar:
        assert len(tar.getnames()) == len(payload) == len(indexed)
        assert set(tar.getnames()) == set(payload) == set(indexed)
        for row in tar.getmembers():
            assert row.isfile() and row.size == indexed[row.name]["bytes"]
            assert transport.sha(tar.extractfile(row).read()) == indexed[row.name]["sha256"]
    report = {
        "git_readback": git, "release": release["html_url"], "release_id": release["id"],
        "archive_sha256": bound["sha256"], "archive_bytes": len(actual),
        "index_sha256": transport.sha(returned["ROUND.INDEX.json"]),
        "verified_blocks": len(bound["blocks"]), "verified_members": len(indexed),
        "cleanup_candidates": originals, "new_global_credit": 0,
    }
    save(proof / "VERIFIED.json", transport.encoded(report))
    for identity in originals:
        path = ROOT / identity["path"]
        assert signature(path) == identity
        path.unlink()
    report["reclaimed_allocated_bytes"] = sum(row["allocated"] for row in originals)
    save(proof / "REMOTE_CLOSURE.json", transport.encoded(report))
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("source", "baseline", "corrected"))
    stage = parser.parse_args().stage
    assert os.sched_getaffinity(0) == {5}
    with (ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if stage == "source":
            source()
        elif stage == "baseline":
            archive(PILOT, "phase-v2282-rpp-route-baseline-20261205")
        else:
            archive(OUT, "phase-v2283-rpp-registered-20261205")


if __name__ == "__main__":
    main()
