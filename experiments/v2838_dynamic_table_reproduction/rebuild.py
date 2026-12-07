"""Rebuild the six-layout Phase outcome table from verified Release downloads."""

import argparse
from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import tarfile


HERE = Path(__file__).resolve().parent
VERIFIER = HERE.parent / "v2725_north_reproduction_package/verify_archive.py"
METHODS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
LABELS = ("RP-CCR", "Axis-only RP-CCR", "RPP", "DWA", "MPPI")
OUTCOMES = ("strict_arrival", "safety_refusal", "other_nonarrival", "technical_censor", "unexecuted")


def read(path):
    return json.loads(path.read_bytes())


def rebuild(downloads):
    spec = spec_from_file_location("phase_archive_verifier", VERIFIER)
    verifier = module_from_spec(spec)
    spec.loader.exec_module(verifier)
    manifest = read(HERE / "SOURCES.json")
    layouts = {}
    counts = {method: Counter() for method in METHODS}
    for entry in manifest["layouts"]:
        folder = downloads / entry["directory"]
        receipt_path = HERE / entry["receipt"]
        if sha256(receipt_path.read_bytes()).hexdigest() != entry["receipt_sha256"]:
            raise ValueError(f"Receipt differs for {entry['layout']}")
        archive = folder / "ROUND.tar.gz"
        proof = verifier.verify(receipt_path, folder / "ROUND.INDEX.json", archive)
        name = entry["ledger"]
        with tarfile.open(archive, "r:gz") as pack, pack.extractfile(name) as stream:
            raw = stream.read()
        digest = sha256(raw).hexdigest()
        receipt = read(receipt_path)
        if digest != receipt["git_readback"]["files"][name]:
            raise ValueError(f"Ledger bytes differ from Git for {entry['layout']}")
        arms = json.loads(raw)["arms"]
        phases = entry["phases"]
        if set(arms) != {f"{phase}-{method}" for method in METHODS for phase in phases}:
            raise ValueError(f"Assignments differ for {entry['layout']}")
        arrivals = {method: [] for method in METHODS}
        outcomes = Counter()
        for method in METHODS:
            for phase in phases:
                outcome = arms[f"{phase}-{method}"]["classification"]
                if outcome not in OUTCOMES:
                    raise ValueError(f"Unknown outcome for {entry['layout']}, {phase}, {method}: {outcome}")
                counts[method][outcome] += 1
                outcomes[outcome] += 1
                if outcome == "strict_arrival":
                    arrivals[method].append(phase)
        layouts[entry["layout"]] = {
            "strict_arrivals_by_method": arrivals,
            "outcomes": {key: outcomes[key] for key in OUTCOMES},
            "ablation_arrival_difference": {
                phase: int(phase in arrivals["rp-ccr"]) - int(phase in arrivals["rp-ccr-axis"]) for phase in phases
            },
            "ledger_sha256": digest, "commit": proof["git_commit"], "release": receipt["release"],
        }
    by_method = {method: {key: row[key] for key in OUTCOMES} for method, row in counts.items()}
    if len(layouts) != 6 or any(sum(row.values()) != 12 for row in by_method.values()):
        raise ValueError("The registered six-layout table must include twelve assignments per method")
    return {"layouts": layouts, "outcomes_by_method": by_method}


def markdown(result):
    lines = [
        "| Method | Registered | Strict stopped arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for method, label in zip(METHODS, LABELS):
        totals = result["outcomes_by_method"][method]
        values = (label, sum(totals.values()), *(totals[status] for status in OUTCOMES))
        lines.append("| " + " | ".join(map(str, values)) + " |")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloads", type=Path, help="Folder containing the six named downloads")
    parser.add_argument("--markdown", action="store_true", help="Print the method totals table")
    args = parser.parse_args()
    result = rebuild(args.downloads)
    print(markdown(result) if args.markdown else json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
