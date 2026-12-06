"""Verify downloaded Phase evidence against its Release and Git receipt."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(condition, context):
    if not condition:
        raise ValueError(f"Evidence verification failed for {context}")


def verify(receipt_path, index_path, archive_path):
    receipt = json.loads(receipt_path.read_bytes())
    index_bytes = index_path.read_bytes()
    check(sha(index_bytes) == receipt["index_sha256"], "the release index")
    index = json.loads(index_bytes)
    check(index["sha256"] == receipt["archive_sha256"], "the declared archive SHA-256")
    check(archive_path.stat().st_size == index["bytes"] == receipt["archive_bytes"], "the archive byte count")
    check(len(index["blocks"]) == receipt["verified_blocks"], "the number of blocks")

    digest = hashlib.sha256()
    with archive_path.open("rb") as stream:
        for block in index["blocks"]:
            check(stream.tell() == block["offset"], "the block offset")
            data = stream.read(block["bytes"])
            check(len(data) == block["bytes"] and sha(data) == block["sha256"], f"block at byte {block['offset']}")
            digest.update(data)
        check(not stream.read(1) and digest.hexdigest() == index["sha256"], "the complete archive")

    expected = {row["name"]: row for row in index["members"]}
    check(len(expected) == len(index["members"]) == receipt["verified_members"], "the number of distinct members")
    seen = set()
    with tarfile.open(archive_path, "r:gz") as stream:
        for member in stream:
            check(member.isfile() and member.name in expected and member.name not in seen, member.name)
            row = expected[member.name]
            check(member.size == row["bytes"], member.name)
            with stream.extractfile(member) as data:
                check(sha(data.read()) == row["sha256"], member.name)
            seen.add(member.name)
    check(seen == expected.keys(), "the complete set of members")
    for path, digest in receipt["git_readback"]["files"].items():
        check(path in expected and expected[path]["sha256"] == digest, path)
    return {
        "release_id": receipt["release_id"],
        "git_commit": receipt["git_readback"]["commit"],
        "verified_blocks": len(index["blocks"]),
        "verified_members": len(seen),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("receipt", "index", "archive"):
        parser.add_argument(arg, type=Path)
    paths = parser.parse_args()
    print(json.dumps(verify(paths.receipt, paths.index, paths.archive), sort_keys=True))


if __name__ == "__main__":
    main()
