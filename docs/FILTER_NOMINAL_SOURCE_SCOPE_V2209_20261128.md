# Selected filter sources share a nominal file; the witness attempt is unqualified

Preliminary byte inspection of the selected V2151 PSF and V2141 PCBF local
sources found identical `nominal.py`, `request.py`, `geometry.py` and
`kinematics.py` bytes. The nominal file SHA is
`4d4489fa8e4e2b3181a13e0e44b46f41b2e368878073d12394c41ef2780bc196`.
It declares speed0.08m/s, lookahead0.6m and curvature1/1.32. Both include the
same measured rear-origin command and route-reanchoring functions. This is a
useful source seam for a future fixed-nominal contrast, not proof of equal
realized route, observation, controller memory or command values.

The one bounded C2209 AST/report attempt did not qualify. Its assertion expected
`range(20)` in the selected PCBF navigation source; a subsequent direct line
read shows `for cycle in range(250)` at line31, plus1250native component limits.
The stale descriptive module docstring still says twenty cycles. The actual
selected source is the longer progress component, not the earlier20-query
component. The first result retains `passed=false`/`AssertionError()` and no
completed SHA/AST result. The absent traceback means the saved error alone
does not identify a precise failing assertion; the observed incompatible
expectation is independently documented without rerunning the helper.

Keep this branch CLOSED_UNQUALIFIED. No expected-value fix, new report layout,
re-execution or renamed helper is authorized by this analysis. This is an
analysis-harness failure, not a new PCBF numerical refusal or source mutation.

The preliminary current-request diff changes the native tick bound from1250
in PCBF to57800 in PSF. Their selected filter files differ at the PCBF-only
auxiliary initial slack expression: the PSF copy includes an extra0.01, whereas
the selected PCBF copy does not. The selected PSF context asserts METHOD==PSF;
the differing expression resides inside the kind==PCBF branch. This source
placement does not justify claiming a measured effect or a matched solver
experiment. No method or initializer is changed here.

The navigation scopes also differ: the PSF source permits up to2500queries and
handles full-route/gear-segment progression; the selected PCBF source attempts
up to250five-native cycles on its declared component. Their historical outcomes
must not be compared as matched full-task filter-module outcomes. These planned
limits are not actual work counts: the saved PCBF failure still occurred on the
82nd auxiliary solve after81applied queries, and PSF's saved route attempt still
closed technically after999queries. Neither result is rerun or replaced.

Future PSF/PCBF module comparison needs an actual nominal-only arm with the
same nominal source, causal inputs, route/memory, common execution schedule and
external supervisor. Shared nominal bytes alone establish none of the physical
contrast or native-author theoretical assumptions. The new shared-group
0.1m/s cap does not silently change this old nominal's0.08m/s speed.

No historical module/function/NLP/model/Source/plant/replay/audit executed.
Original120/20/new8 and all closed qualification branches remain unchanged.
New artifacts are LOCAL after d6dae/sealed V2185; no old remote coverage is
claimed. This scope uses existing S2152 under its joint2MiB cap, with no new
runroot, capacity credit or runtime authority.
