"""Fast-forward exact Phase Git objects using authenticated API reads and writes."""
from datetime import datetime
import json
import subprocess


def use_object_api(base):
    record = base.record
    transport = record.transport
    gh, run = str(transport.GH), transport.run
    ref = record.REF
    refs = ref.removeprefix("refs/")
    endpoint = record.API + "/git/"
    original_api = base.transport_api

    def api(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                retry = isinstance(error, subprocess.TimeoutExpired) or "timeout" in str(error).lower()
                if value is not None or not retry or attempt == 2:
                    raise

    base.transport_api = api
    transport.api = api

    def current():
        response = api(endpoint + "ref/" + refs)
        assert response["ref"] == ref and response["object"]["type"] == "commit"
        return response["object"]["sha"]

    def git(*arguments):
        return run(["git", *arguments]).stdout

    def sync(paths, message):
        names = sorted({str(path.relative_to(base.ROOT)) for path in paths})
        assert names and not git("diff", "--cached", "--name-only")
        parent = git("rev-parse", "HEAD").decode().strip()
        assert current() == parent
        git("add", "-f", "--", *names)
        changed = git("diff", "--cached", "--name-only").decode().splitlines()
        assert changed and set(changed) <= set(names)
        tree = []
        for name in changed:
            mode, oid, stage, path = git("ls-files", "--stage", "--", name).decode().split()
            assert mode == "100644" and stage == "0" and name == path
            tree.append({"path": name, "mode": mode, "type": "blob",
                         "content": git("cat-file", "blob", oid).decode()})
        git("commit", "-m", message)
        commit = git("rev-parse", "HEAD").decode().strip()
        headers, body = git("cat-file", "commit", commit).decode().split("\n\n", 1)
        tree_line, parent_line, author_line, committer_line = headers.splitlines()
        assert parent_line == "parent " + parent
        tree_id = tree_line.removeprefix("tree ")
        parent_tree = git("rev-parse", parent + "^{tree}").decode().strip()
        assert api(endpoint + "trees", value={"base_tree": parent_tree, "tree": tree})["sha"] == tree_id

        def identity(line):
            name, rest = line.split(" ", 1)[1].rsplit(" <", 1)
            email, date = rest.split("> ", 1)
            seconds, offset = date.split()
            tz = datetime.strptime(offset, "%z").tzinfo
            return {"name": name, "email": email, "date": datetime.fromtimestamp(int(seconds), tz).isoformat()}

        expected = {"message": body, "tree": tree_id, "parents": [parent],
                    "author": identity(author_line), "committer": identity(committer_line)}
        recovered = api(endpoint + "commits", value=expected)
        assert recovered["sha"] == commit and recovered["tree"]["sha"] == tree_id
        assert [row["sha"] for row in recovered["parents"]] == [parent]
        assert current() == parent
        try:
            response = run([gh, "api", "--method", "PATCH", endpoint + "refs/" + refs, "--input", "-"],
                           data=json.dumps({"sha": commit, "force": False}).encode(), timeout=30)
            assert json.loads(response.stdout)["object"]["sha"] == commit
        except (RuntimeError, subprocess.TimeoutExpired):
            assert current() == commit
        assert current() == commit

    def routed(arguments, **kwargs):
        if arguments == ["git", "ls-remote", "--heads", "origin", ref]:
            return subprocess.CompletedProcess(arguments, 0, f"{current()}\t{ref}\n".encode(), b"")
        return run(arguments, **kwargs)

    record.sync = sync
    transport.run = routed


def read_small_assets(record):
    original = record.get_bytes

    def read(asset, token, expected=None):
        if asset["size"] > 4 * 1024**2:
            return original(asset, token, expected)
        url = f"https://api.github.com/{record.API}/releases/assets/{asset['id']}"
        gh = [str(record.transport.GH), "api", url, "-H", "Accept: application/octet-stream"]
        curl = ["curl", "--silent", "--show-error", "--fail", "--location", "--ipv4",
                "--http1.1", "--max-time", "14", "--config", "-", "-H",
                "Accept: application/octet-stream", "--url", url]
        config = ("header = " + json.dumps("Authorization: Bearer " + token) + "\n").encode()
        for cmd, data in ((gh, None), (curl, config), (gh, None), (curl, config), (gh, None)):
            try:
                result = record.transport.run(cmd, data=data, timeout=16, check=False)
            except subprocess.TimeoutExpired:
                continue
            raw, digest = result.stdout, asset.get("digest")
            if (not result.returncode and len(raw) == asset["size"]
                    and (expected is None or expected == raw)
                    and (not digest or digest == "sha256:" + record.transport.sha(raw))):
                return raw
        raise OSError(f"Verified asset download unavailable for {asset['name']} ({asset['id']})")

    record.get_bytes = read
