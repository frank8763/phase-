# Saved MJB and installed SDK ABI readout, zero MuJoCo imports

Read the already saved/pinned S2176 scene_model.mjb as bytes; NEVER load it via
MuJoCo or construct model/data/renderer/solver. One CPU5/nice19 original Phase
readonly namespace child uses importlib.metadata only to locate installed SDK
headers, verifies header bytes against wheel RECORD hashes when present, and
preprocesses mjxmacro.h to obtain exact serialized scalar/pointer schema names.
No C compilation/linking/execution, no package import or FFI: cpp preprocessing
is text IO. Report actual SDK version, headerSHA, schema capsule and model prefix.

The pinned MuJoCo3.9.0 engine_io.c primary source describes five header ints,
MJMODEL_SIZES in order, then options/visual/statistic and packed pointer arrays:
https://raw.githubusercontent.com/google-deepmind/mujoco/3.9.0/src/engine/engine_io.c
This supports a conditional byte-parser interpretation, not proof that the
installed native binary was compiled from that tag. Bind scalar section only
when actual header count/version/size typedef match; otherwise preserve unknown.
Do not infer a future contact bound from a deprecated/unlimited nconmax, arena
bytes alone, observed contact maxima or XML without compiled-array binding.

Readout<=120s/stdout<=512KiB/report<=24KiB, precharge48KiB S2152/joint<2MiB.
No old model replay/audit/requery/requalification, no V2183codec/layout retry,
no global credit/reset/cleanup. Model is an already remote-closed input and
is NOT rearchived: retain its exact SHA/path and existing scene contract. New
compressed schema capsule/result and code get one new Git/Release actual all
block/member/whole/indexSHA verification. SDK full headers are not copied into
the report; exact header hashes and generated schema capsule are preserved.
Late checkpoint/current/handoff LOCAL.0Source/NLP/model/physics/replay/audit,
48formal unexecuted and120/20/new8 unchanged; no physical permission from IO.
