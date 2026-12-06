"""Complete the exact already-registered east RPP archive."""
import io
import json
import subprocess
import tarfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit


ASSETS = ("ROUND.tar.gz", "ROUND.INDEX.json")


def retry_asset_upload(record):
    original_upload = record.asset_transfer

    def upload(url, *, source=None, target=None):
        if source is None:
            return original_upload(url, source=source, target=target)
        parsed = urlsplit(url)
        release_id = int(parsed.path.split("/")[-2])
        expected, = parse_qs(parsed.query)["name"]
        assert source.name == expected
        for attempt in range(3):
            try:
                return original_upload(url, source=source, target=target)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                if isinstance(error, RuntimeError) and not any(code in str(error) for code in (
                    "Empty reply from server", "Connection reset", "timed out", "502", "503", "504",
                )):
                    raise
                release = record.transport.api(f"{record.API}/releases/{release_id}")
                existing = [item for item in release["assets"] if item["name"] == expected]
                if existing:
                    asset, = existing
                    assert asset["state"] == "uploaded" and asset["size"] == source.stat().st_size
                    return record.transport.encoded(asset)
                if attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    record.asset_transfer = upload


def recover(base, directory, terminal):
    record = base.record
    root = record.ROOT
    net = record.transport
    metadata = base.read(directory / "RELEASE.json")
    closure = directory / "REMOTE_CLOSURE.json"
    assert not closure.exists() and not (directory / "VERIFIED.json").exists()
    identity = [record.signature(directory / name) for name in ASSETS]
    expected = {name: (directory / name).read_bytes() for name in ASSETS}
    index = json.loads(expected["ROUND.INDEX.json"])
    members = {row["name"]: row for row in index["members"]}
    commit = net.run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
    assert commit == "39297dcce7765a8fc31ad030669912c08a627f0a"
    tracked = net.run(["git", "ls-tree", "-r", "--name-only", commit, "--", *members]).stdout.decode().splitlines()
    git = record.readback([root / path for path in tracked])
    assert git["commit"] == commit
    for path, sha in git["files"].items():
        assert members[path]["sha256"] == sha, path
    for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
        path = terminal / name
        assert str(path.relative_to(root)) in git["files"] and base.read(path)["passed"]

    release = net.api(f"{record.API}/releases/{metadata['id']}")
    assert release["tag_name"] == metadata["tag"] and release["html_url"] == metadata["url"]
    tag = net.run(["git", "ls-remote", "--tags", "origin", "refs/tags/" + metadata["tag"]], timeout=15)
    assert tag.stdout.decode().split() == [commit, "refs/tags/" + metadata["tag"]]
    token = net.run([str(net.GH), "auth", "token"]).stdout.decode().strip()
    asset_table = {row["name"]: row for row in release["assets"]}
    assert set(asset_table) <= set(ASSETS) and ASSETS[0] in asset_table
    archive = record.get_bytes(asset_table[ASSETS[0]], token, expected[ASSETS[0]])
    if ASSETS[1] not in asset_table:
        url = release["upload_url"].split("{", 1)[0] + "?" + urlencode({"name": ASSETS[1]})
        asset_table[ASSETS[1]] = json.loads(record.asset_transfer(url, source=directory / ASSETS[1]))
    assert asset_table[ASSETS[1]]["name"] == ASSETS[1]
    record.get_bytes(asset_table[ASSETS[1]], token, expected[ASSETS[1]])
    assert len(archive) == index["bytes"] and net.sha(archive) == index["sha256"]
    for row in index["blocks"]:
        block = archive[row["offset"]:row["offset"] + row["bytes"]]
        assert len(block) == row["bytes"] and net.sha(block) == row["sha256"]
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        assert len(tar.getnames()) == len(members) == len(index["members"])
        assert set(tar.getnames()) == members.keys()
        for entry in tar:
            row = members[entry.name]
            assert entry.isfile() and row["bytes"] == entry.size
            assert net.sha(tar.extractfile(entry).read()) == row["sha256"]

    report = {
        "git_readback": git, "release": metadata["url"], "release_id": metadata["id"],
        "archive_sha256": index["sha256"], "archive_bytes": len(archive),
        "index_sha256": net.sha(expected[ASSETS[1]]), "verified_members": len(members),
        "verified_blocks": len(index["blocks"]), "cleanup_candidates": identity, "new_global_credit": 0,
    }
    record.save(directory / "VERIFIED.json", net.encoded(report))
    for item in identity:
        path = root / item["path"]
        assert record.signature(path) == item
        path.unlink()
    report["reclaimed_allocated_bytes"] = sum(row["allocated"] for row in identity)
    record.save(closure, net.encoded(report))
    return closure
