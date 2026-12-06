"""Keep full-stop and terminal-pose constraints inside the native search."""
import ctypes
import hashlib
import subprocess

import numpy as np

def one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def build(source_file, include_dir, folder):
    text = source_file.read_text()
    text = one(text, "const double *route,int route_size,double maxwall",
               "const double *route,int route_size,double goal_yaw,double maxwall")
    text = one(text, "if(!support)return low;", "if(!support)return low-.002;")
    text = one(text, "double targets[5]={-.42722137342572125,-.21361068671286063,0,.21361068671286063,.42722137342572125};",
               "const double cap=std::atan(.6/1.32);double targets[5]={-cap,-.5*cap,0.,.5*cap,cap};")
    text = one(text, " std::vector<double> ss(5*200*8),uu(5*200*4),mm(5*5);",
               " const int full_stop=2200; std::vector<double> ss(full_stop*8),uu(full_stop*4),mm(5*5);")
    old_probe = "int code=expand(node.s.data(),node.m.data(),&zero,&zero,1,200,limits,rates,parameters,ss.data(),uu.data(),mm.data());bool valid=code==0;"
    assert text.count(old_probe) == 2
    text = text.replace(old_probe, old_probe.replace("1,200", "1,full_stop"))
    old_check = "for(int t=0;valid&&t<200;t++)valid=geom.value(ss.data()+t*8,node.elapsed+t+1)>=required;"
    assert text.count(old_check) == 2
    new_check = """for(int t=0;valid&&t<full_stop;t++){
    double *s=ss.data()+t*8;
    valid=geom.value(s,node.elapsed+t+1)>=required&&std::abs(s[3])<=.13&&std::abs(s[4])<=.03&&std::abs(s[5])<=.16;
   }"""
    text = text.replace(old_check, new_check)
    text = one(text, "if(valid&&geom.value(ss.data()+199*8,node.elapsed+200,true)>=required+.02)",
               "if(valid&&geom.value(ss.data()+(full_stop-1)*8,node.elapsed+full_stop,true)>=required+.02)")
    text = one(text, "if(valid&&geom.value(ss.data()+199*8,node.elapsed+200,true)>=required&&std::hypot(ss[199*8]-goal[0],ss[199*8+1]-goal[1])+.08<=.45)",
               """const double *end=ss.data()+(full_stop-1)*8;
   if(valid&&geom.value(end,node.elapsed+full_stop,true)>=required&&std::hypot(end[0]-goal[0],end[1]-goal[1])+.08<=.45
      &&std::abs(std::remainder(end[2]-goal_yaw,2*pi))<=.15&&std::hypot(end[3],end[4])<=.003&&std::abs(end[5])<=.003)""")
    text = one(text, "int nt=direction?5:1,steps=direction?125:200;double speeds[5];",
               """if(!direction&&stopped&&std::abs(node.s[4])<=.003&&std::abs(node.s[5])<=.003)continue;
   int nt=direction?5:1,steps=direction?125:full_stop;double speeds[5];""")

    source, binary = folder / "RPCCR_FULL_BRAKE_SEARCH.cpp", folder / "RPCCR_FULL_BRAKE_SEARCH.so"
    source.write_text(text)
    subprocess.run(["/usr/bin/g++", "-std=c++17", "-O3", "-fPIC", "-shared",
                    "-I", str(include_dir),
                    str(source), "-o", str(binary)], check=True, timeout=90)
    lib = ctypes.CDLL(str(binary))
    array = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    lib.search.argtypes = [array, array, array, array, array, array, ctypes.c_int,
                           array, ctypes.c_int, array, ctypes.c_int, ctypes.c_double,
                           ctypes.c_double, array, array, ctypes.c_int, ctypes.c_double,
                           ctypes.c_double, ctypes.c_int, array, ctypes.POINTER(ctypes.c_int), array]
    lib.search.restype = ctypes.c_int
    return lib, {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, binary)}
