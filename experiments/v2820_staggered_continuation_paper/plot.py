"""Plot the archived V2819 braking certificates from the matched root."""
import argparse
import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
WAVE = RUNS / "v2819_staggered_periodic_reference_continuation"
KEY = "north_staggered_opening_negative_offset_positive_axis_limit"
RECEIPT = RUNS / "phase-v2819-staggered-periodic-reference-continuation-positive-physical-20261206-transport/REMOTE_CLOSURE.json"
OUTPUT = ROOT / "docs/paper_ras/working_20261126/figures/north_staggered_periodic_continuation.svg"


def read_rows():
    drive = WAVE / KEY / "drive"
    path = drive / "REFERENCE_CERTIFICATES.jsonl"
    recorded = path.read_bytes()
    assert recorded == (drive / "RECONSTRUCTED_CERTIFICATES.jsonl").read_bytes()
    receipt = json.loads(RECEIPT.read_bytes())
    assert receipt["git_readback"]["files"][str(path.relative_to(ROOT))] == hashlib.sha256(recorded).hexdigest()
    rows = [json.loads(line) for line in recorded.splitlines()]
    terminal = rows.pop()
    assert terminal["normal_native"] == 8385 and terminal["stop_end"] == 10585
    assert terminal["reason"] == "MOTION_CERTIFICATE_REFUSED" and terminal["fault"] is None
    suffix = [row for row in rows if row["tick"] >= 8320]
    assert [row["tick"] for row in suffix] == list(range(8320, 8386, 5))
    assert all(row["kind"] == "MOVE" and row["outer"] == "causal" for row in suffix)
    proofs = [row["proof"] for row in suffix]
    assert all(p["stop_native"] == 2200 and p["motion_native"] == 5 for p in proofs)
    assert [p["admitted"] for p in proofs] == [True] * 13 + [False]
    assert all(p["required_m"] == proofs[0]["required_m"] for p in proofs)
    return suffix, proofs


def plot(output):
    suffix, proofs = read_rows()
    floor = proofs[0]["required_m"]
    ticks = [row["tick"] for row in suffix]
    reserve = [1000 * (p["actor_stop_m"] - floor) for p in proofs]
    assert all(value >= 0 for value in reserve[:-1]) and reserve[-1] < 0
    matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.hashsalt": "phase-staggered-periodic"})
    fig, ax = plt.subplots(figsize=(7.1, 3.3), layout="constrained")
    ax.axhline(0, color="#455A64", linewidth=1, linestyle="--", label="Admission threshold")
    ax.plot(ticks, reserve, color="#0072B2", linewidth=1.6, marker="o", markersize=4, label="Periodic-history forecast")
    ax.scatter(ticks[-1], reserve[-1], marker="X", s=66, color="#A63D18", zorder=5, label="Refused request")
    ax.set(xlabel="Native decision step", ylabel="Actor braking reserve (mm)",
           xlim=(8318, 8388), ylim=(-13, 67), xticks=[8320, 8335, 8350, 8365, 8385])
    ax.annotate(f"{reserve[-1]:.1f} mm", (ticks[-1], reserve[-1]), xytext=(-12, -2),
                textcoords="offset points", ha="right", va="top", color="#A63D18")
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper right", frameon=False)
    fig.savefig(output, dpi=170, metadata={"Date": None} if output.suffix == ".svg" else None)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=OUTPUT)
    plot(parser.parse_args().output)
