"""Reuse the trusted production recurrence in the guided edge expander."""
import ctypes
import hashlib
import subprocess

import numpy as np

STOP = 2200


def expand_source(production_file, original_accelerator):
    production = production_file.read_text()
    original = original_accelerator.read_text()
    header, separator, _ = original.partition('extern "C" int expand(')
    assert separator
    _, separator, tail = production.partition("        double desired[4] = {u[0], u[1], 0., 0.};")
    assert separator
    body, separator, _ = tail.partition("        const double clearance =")
    assert separator
    return header + """
#include <limits>
extern "C" int expand(
 const double *initial,const double *memory,const double *targets,const double *speeds,int nt,int steps,
 const double *limits,const double *rates,const double *p,double *states,double *controls,double *memories){
 const double maxk = std::tan(.42722137342572125) / .6;
 for(int action=0;action<nt;++action){
  double s[8],u[4];
  std::copy(initial,initial+8,s);
  std::copy(memory,memory+4,u);
  double integral=memory[4];
  const double v=clip(speeds[action],-.15,.30);
  const double w=clip(v*std::tan(targets[action])/.6,-std::abs(v)*maxk,std::abs(v)*maxk);
  for(int i=0;i<steps;++i){
        double desired[4] = {u[0], u[1], 0., 0.};
""" + body + """
        std::copy(s,s+8,states+(action*steps+i)*8);
        std::copy(u,u+4,controls+(action*steps+i)*4);
  }
  std::copy(u,u+4,memories+action*5);
  memories[action*5+4]=integral;
 }
 return 0;
}
"""


def build(source_file, production_file, original_accelerator, folder):
    source = source_file.read_text()
    include = '#include "../v1046_retreat_entry_timed_route/fast_predict.cpp"'
    assert source.count(include) == 1
    text = source.replace(include, expand_source(production_file, original_accelerator))
    before = "if(std::abs(q[3])>.13||std::abs(q[4])>.03||std::abs(q[5])>.16||geom.value(q,node.elapsed+t+1)<required)"
    after = ("if((direction&&std::min(direction*uu[(j*steps+t)*4+2],direction*uu[(j*steps+t)*4+3])< -1e-10)"
             "||std::abs(q[3])>.13||std::abs(q[4])>.03||std::abs(q[5])>.16||geom.value(q,node.elapsed+t+1)<required)")
    assert text.count(before) == 1
    text = text.replace(before, after)
    artifact, binary = folder / "RPCCR_COMMON_ALLOCATOR_SEARCH.cpp", folder / "RPCCR_COMMON_ALLOCATOR_SEARCH.so"
    artifact.write_text(text)
    subprocess.run(["/usr/bin/g++", "-std=c++17", "-O3", "-fPIC", "-shared",
                    str(artifact), "-o", str(binary)], check=True, timeout=90)
    lib = ctypes.CDLL(str(binary))
    array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    lib.search.argtypes = [array, array, array, array, array, array, ctypes.c_int,
                           array, ctypes.c_int, array, ctypes.c_int, ctypes.c_double,
                           ctypes.c_double, array, array, ctypes.c_int, ctypes.c_double,
                           ctypes.c_double, ctypes.c_int, array, ctypes.POINTER(ctypes.c_int), array]
    lib.search.restype = ctypes.c_int
    lib.expand.argtypes = [array, array, array, array, ctypes.c_int, ctypes.c_int, array, array, array, array, array, array]
    lib.expand.restype = ctypes.c_int
    return lib, {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (artifact, binary)}


def fixture(lib, initial, memory, limits, rates, params, actions, trace_file):
    states, controls, offset = [], [], 0
    targets = np.linspace(-np.arctan(.6 / 1.32), np.arctan(.6 / 1.32), 5)
    rows = [*actions]
    if rows[-1][0] != 10:
        rows.append([10, STOP, rows[-1][2] + STOP])
    for code, length, absolute in rows:
        assert offset + length == absolute
        speed = .08 if code < 5 else -.03 if code < 10 else 0.
        target = targets[code % 5] if code < 10 else 0.
        observed = np.zeros((length, 8))
        applied = np.zeros((length, 4))
        next_memory = np.zeros(5)
        assert lib.expand(initial, memory, np.array([target]), np.array([speed]), 1, length,
                          limits, rates, params, observed, applied, next_memory) == 0
        initial, memory = observed[-1].copy(), next_memory
        states.extend(observed)
        controls.extend(applied)
        offset += length
    with np.load(trace_file, allow_pickle=False) as trace:
        state_error = float(np.max(abs(np.asarray(states) - trace["python_common_states"])))
        control_error = float(np.max(abs(np.asarray(controls) - trace["python_common_controls"])))
    return {"native_steps": offset, "state_max_abs_error": state_error, "ctrl_max_abs_error": control_error,
            "passed": max(state_error, control_error) <= 1e-8}
