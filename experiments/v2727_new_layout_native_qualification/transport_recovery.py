"""Reconnect an uncertain Release asset upload."""
import subprocess
import time
from urllib.parse import parse_qs, urlsplit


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

