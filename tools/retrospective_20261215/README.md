# Phase archive access

The checkout on this branch provides the recovery tools for the December 2026 snapshot. The underlying Git base is preserved. Downloading research material requires a GitHub account with access to the repository's unpublished releases. The scripts do not start a simulator, train a model or change an existing file.

Use Python 3.10+, Git, GitHub CLI, GNU timeout and zstd. Sign in with GitHub CLI and start in a fresh checkout of this branch. The checked-in RECOVERY.json pins the expected byte counts and SHA-256 values. The first two commands verify the index and install it in the checkout. The third command lists one archived directory without downloading its data.

```bash
T=tools/retrospective_20261215
python3 -B "$T/bootstrap.py" verify
python3 -B "$T/bootstrap.py" install
python3 -B "$T/restore.py" list runs/v2905_confirmation_heldout_arm_0001/drive
```

Read records/retrospective_20261215/README.md before selecting data. Use the verify action to check a specific path without installing its contents. Use restore with an exact repository path to recreate a missing file. An unrecognized path, a digest error or a conflicting file stops the operation. The optional author export is isolated in a new directory. No removal instructions are applied.
