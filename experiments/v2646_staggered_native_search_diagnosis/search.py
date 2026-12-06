"""Add a public-route priority to the existing bounded search frontier."""
import ctypes
import hashlib
from pathlib import Path
import subprocess

import numpy as np


PRIORITY = """
 // The public route changes queue order only. It does not authorize edges.
 struct RoutePoint {double x,y,c,s,remaining;};
 std::vector<RoutePoint> hints(route_size);
 double remaining=0.;
 for(int j=route_size-1;j>=0;--j){
  if(j+1<route_size){
   remaining+=std::hypot(route[3*j]-route[3*(j+1)],route[3*j+1]-route[3*(j+1)+1]);
  }
  hints[j]={route[3*j],route[3*j+1],std::cos(route[3*j+2]),std::sin(route[3*j+2]),remaining};
 }
 auto priority=[&](const Node&n){
  const double cn=std::cos(n.s[2]),sn=std::sin(n.s[2]);
  double nearest=std::numeric_limits<double>::infinity(),value=0.;
  for(const auto&p:hints){
   const double dx=n.s[0]-p.x,dy=n.s[1]-p.y,angle=std::max(0.,1.-cn*p.c-sn*p.s);
   const double match=dx*dx+dy*dy+.16*angle;
   if(match<nearest){
    nearest=match;
    value=p.remaining+3.*std::hypot(dx,dy)+.25*angle;
   }
  }
  return n.g+2.5*value;
 };
"""


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def binding(old_file, directory, route):
    assert route.ndim == 2 and route.shape[1] == 3 and len(route) >= 2 and np.isfinite(route).all()
    original = old_file.read_text()
    variant = replace_once(original, "const double *goal,double maxwall",
                           "const double *goal,const double *route,int route_size,double maxwall")
    variant = replace_once(variant, " std::priority_queue<Entry> heap;heap.push({2.5*heuristic(root),0,0});",
                           PRIORITY + " std::priority_queue<Entry> heap;heap.push({priority(root),0,0});")
    variant = replace_once(variant, "heap.push({child.g+2.5*heuristic(child),child.g,id});",
                           "heap.push({priority(child),child.g,id});")
    source, binary = directory / "RPCCR_ROUTE_PRIORITY.cpp", directory / "RPCCR_ROUTE_PRIORITY.so"
    source.write_text(variant)
    subprocess.run([str(Path("/usr/bin/g++")), "-std=c++17", "-O3", "-fPIC", "-shared",
                    "-I", str(old_file.parent), str(source), "-o", str(binary)], check=True, timeout=90)
    lib = ctypes.CDLL(str(binary))
    arr = np.ctypeslib.ndpointer(dtype=np.float64, flags="C_CONTIGUOUS")
    lib.search.argtypes = [arr, arr, arr, arr, arr, arr, ctypes.c_int, arr, ctypes.c_int, arr,
                           ctypes.c_int, ctypes.c_double, ctypes.c_double, arr, arr, ctypes.c_int,
                           ctypes.c_double, ctypes.c_int, arr, ctypes.POINTER(ctypes.c_int), arr]
    lib.search.restype = ctypes.c_int

    class Search:
        @staticmethod
        def search(*args):
            return lib.search(*args[:14], route, len(route), *args[14:])

    evidence = {"native_priority_source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "native_priority_binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                "public_body_route_count": len(route), "route_sha256": hashlib.sha256(route.tobytes()).hexdigest()}
    return Search(), evidence
