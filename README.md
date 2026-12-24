# RP-CCR · Replanning for a stopped goal pose

**Non-learning Ackermann simulation study** · [中文复现说明](README_zh.md) · [Rights and availability](NOTICE.md)

Can a vehicle still brake after a successful motion but fail to find a certified forward action at its next observation? This archive separates that measured event from failure to brake, discretionary rejection of a feasible candidate, and the final stopped-goal outcome.

Download the complete version labelled **rpccr-repro-20261224-v1**. Extract its source ZIP and run from the root of the extracted directory. All inputs to the main analysis are present. No other repository, credentials, trained weights or external data downloads are required. Public download is enabled. The licence for original contributions is pending.

## 1. Verify the paper without running a vehicle

Python 3.10 with NumPy is sufficient. Use a new output directory for each table export.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install numpy==2.2.6
bash reproduce.sh stats
bash reproduce.sh tables --out output/tables
```

Run with assertions enabled. The statistical checks run locally and do not edit the archive. They read the saved outcomes, decisions, input manifests and integrity checks. The main script verifies all packaged file hashes before analysis. If the platform automatically changes line endings, use the source ZIP with the original bytes.

| Question | Executable | Inputs |
|---|---|---|
| Which forward candidates survived handover, and which arms reached the goal? | [check_study.py](check_study.py) | [control and endpoint records](records/), [decision and certificate logs](decisions/) |
| How often did a side check override a warning? | [check_guard.py](check_guard.py) | Actual certificates and [old/new case ledger](data/ledger.json) |
| How do paired estimates and confidence intervals change with guard and speed range? | [recompute.py](recompute.py) | [case data](data/), 100,000 stratified layout resamples and whole-layout sign flips |
| What happened in the pilots and timing diagnostics? | [report/verify.py](report/verify.py) | [audit](report/audit/), [S3](report/S3/), [S4](report/S4/), [S5c](report/S5c/) |
| What do the earlier controls and adapted platforms support? | [check_history.py](check_history.py) | [historical summaries and interrupted frames](evidence.zip), [platform context](report/context/) |
| How can I obtain case-level CSV tables? | [tables.py](tables.py) | Paired contrasts, adjudicated handovers, archived attempts and historical platform totals |

### Reading the results

The order is RP-CCR followed by multi-segment direct shooting. An entry is a number of strict stopped-goal successes, not a run count. Each layout contributes two initial phases. Signs are flipped jointly for these phases. Pointwise percentile intervals and discrete exact p values need not give identical borderline decisions.

| Series | Stopped, RP-CCR | Stopped, shooting | Layout p | Interpretation |
|---|---:|---:|---:|---|
| N | 51/64 | 42/64 | .022461 | Original independent paused-clock comparison. Difference +14.06 percentage points, 95% interval [4.69, 23.44] |
| F | 49/64 | 31/64 | .000534 | New layouts and changed frequencies. Holm p = .001602 in the three secondary contrasts |
| N matched speed range | 50/64 | 43/64 | .252686 | Same N layouts, no new independent sample |
| G | 56/64 | 42/64 | .011181 | Reverse allowed. The interrupted shooting run is scored as unsuccessful in this sensitivity analysis |
| J plus Jb | 59/64 | 45/64 | .005005 | Reverse allowed. Eight initial technical failures and their path correction are recorded separately |
| S | 11/16 | 13/16 | .625 | Continuous-clock pilot |
| S2 | 12/16 | 10/16 | .750 | Same layouts, modified exit handling |

A handover event requires a previously admitted forward segment, an admissible stand-alone brake at the next observation, and at least one tested forward proposal, with none both admitted and predicting at least 5 mm progress. N has 5 versus 16 affected starts and F has 7 versus 32. These are retrospective diagnostics of the finite tested sets. They do not establish physical impossibility or causal mediation. A zero count of tested candidates does not count as an event.

The whole-track veto sensitivity analysis returns 51 versus 38, 50 versus 39, and 45 versus 31 on N, matched-speed N, and F. These comparisons retain their own Holm family and do not replace N. Of 384 arm records in that analysis, 188 were rerun and 196 are documented reuse. The first two contrasts changed because shooting lost four successes. The effect weakened on F. The live-clock analyses do not establish a real-time advantage.

## 2. Replay the physics or run both planners from a common reset

Tested on x86-64 Linux with Python 3.10, MuJoCo 3.9.0, NumPy 2.2.6, SciPy 1.13.1 and PyOpenGL 3.1.10. Use the CPU build of MuJoCo and the original binary-model version. The simulator also needs OSMesa, zstd, a C++17 compiler and Linux util-linux. Example for Ubuntu or Debian, with a Python 3.10 environment already active:

```bash
sudo apt-get install g++ zstd libosmesa6 util-linux
python -m pip install -r requirements.txt
bash reproduce.sh build
bash reproduce.sh replay N N101_A_full
bash reproduce.sh solve N N101_A_full
bash reproduce.sh solve N N101_A_shooting
bash reproduce.sh observations N N101_A_full --out output/observations
```

[simulate.py](simulate.py) has two distinct modes. **Replay** takes the frozen integration state and run-length encoded target speed, yaw rate and staleness flag. It passes them through the vehicle controller and advances MuJoCo. It does not inject recorded positions. Eight native arrays are compared by SHA-256. Use `--output output/case.npz` with an existing parent directory to save reconstructed arrays. `--fast` skips both footprint checks and is for preliminary replay only.

**Solve** loads the same model, start and task, regenerates causal sensor observations, runs the local planner and advances the vehicle. The planner receives a public scene description and measurements. The replay command stream, reference end state and future observations are not supplied to the solver. Both proposal systems share the same vehicle and certification logic. Compare the printed classification, distance, clearance and array hashes. The original independent adjudication remains in the records. A new solve does not recertify an original experiment. Differences on machines with different native libraries are possible. In the live-clock pilots, planning latency changes the physical state, so a new solve is not expected to be bitwise deterministic.

[rebuild_observations.py](rebuild_observations.py) rebuilds the 32-ray observations and ground contacts and checks their uncompressed JSON hashes, including the saved interruption frame for contact checks only. [build.py](build.py) compiles four CPU kernels from the included sources. The original modules in [experiments](experiments/) are imported by the portable runner. Their historical host-specific entry points are not needed.

## 3. Batch examples

```bash
bash reproduce.sh batch replay N --jobs 4 --out output/N-replay
bash reproduce.sh batch solve N --jobs 4 --out output/N-solve
bash reproduce.sh batch solve J Jb --jobs 4 --out output/J-verified
bash reproduce.sh batch replay Z --jobs 4 --out output/Z-replay
```

Each case runs in a new process on an allowed CPU. Use 1–16 jobs within the host affinity mask. [batch.py](batch.py) saves individual output and `checks.json`, and returns a failing status for errors or unexpected deterministic mismatches. Live-clock differences remain recorded as differences. Use `--key N101_A_full --key N101_A_shooting` to restrict a batch. Outputs are never merged into evidence files.

| Alias | Published configuration |
|---|---|
| N, F | Paused-clock main and changed-frequency experiments |
| S05, R05 | Matched direct-shooting study and RP-CCR component study. Select the shooting and all05 keys for the matched-speed contrast |
| NG, NF | Revised veto, full N and paired restarts on matched-speed N and F. NF contains 60 new executions, not a new 256-run experiment |
| G, Gr | First reverse-capable batch and remaining unissued keys |
| J, Jb | Initial 8 valid shooting runs plus 120 corrected or previously unissued runs. The 8 technical attempts remain available for replay. The J shooting files were unchanged in Jb |
| S, S2 | Full, ablated and shooting arms, live clock |
| Z | Earlier internal branch ablation, replay only |
| An exact q3_ archive basename | Replay of other development histories |

## 4. Evidence map

* [records/index.json](records/index.json) lists 2,019 saved attempts across 38 series and 30,031,616 logged native steps. These include development, reused tasks, interruptions and technical censoring. They are not independent samples. [legacy](legacy/) separately holds the 128 original Z trajectories. The separate release asset RPCCR-ZT-36.zip contains the original trace evidence for the 24 Z and 12 T non-arrivals, with overlap on Z.
* Each records ZIP holds a JSON entry per arm and task definitions under tasks/. It includes the public map, actor definition, initial integration state, noise inputs, control runs and hashes of the original arrays. The 405 exact binary model images are stored as one base plus lossless zstd patches. Machine-local timestamps and traceback paths are omitted. In [decisions/index.json](decisions/index.json), 1,977 decision logs have the original bytes and 42 carry additional redacted hashes.
* The two safety interruptions have a final observed frame outside the successfully appended trace. See the interrupted directory of [evidence.zip](evidence.zip). G306_A_shooting at 100.48 s reached 0.148973 m. L106_A_live_shooting at 160.80 s reached 0.149418 m. Replaying their saved prefixes does not turn these into successes. The original G scoring and alternative denominators are printed by the checks. J was completed by a separately registered path fix, not by rerunning unsuccessful navigation.
* [protocols.zip](protocols.zip) contains technical extracts of 73 design notes and the historical source of 783 method and analysis modules. [supplement_manifest.json](supplement_manifest.json) lists original and distributed hashes. Host launchers, account details, unpublished manuscripts, unrelated work and third-party source distributions are excluded. [source_manifest.json](source_manifest.json) identifies the 255 imported or supporting source files and portability edits.
* [figures](figures/) contains the six paper figures and [39 LaTeX equations](figures/equations_zh.md). Recreate the timing and trajectory panels with `python figures/timing.py` and `python figures/guard.py` after installing Matplotlib 3.10.9 and fonts-noto-cjk. See also [the original six-study comparison context](report/context/cross.json). The four-platform allocation ledger has 2,145 entries including 1,425 reused, with incompatible outcome definitions. Zhou's tracking windows and the Li parking example have separate endpoints. No pooled cross-paper win rate is defined. Third-party experiments and software are not redistributed as if they were current RP-CCR runs.

## Release verification

[Per-case verification results](verification/README.md) cover 2,147 stored control sequences (38 q3 batches plus Z), 14 independent replanning examples, and five sensor/contact reconstructions. These are software checks, not extra observations in the paper.
