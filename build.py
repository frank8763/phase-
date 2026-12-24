"""Compile the project CPU kernels. Run from the repository root."""
import os,subprocess,hashlib
from pathlib import Path
root=Path(__file__).resolve().parent
for src in ['runs/v2653_staggered_rpccr_production_search/solvers/RPCCR_COMMON_ALLOCATOR_SEARCH.cpp','runs/v2939_forecast_proposal/FORECAST_SEARCH_V2.cpp']:
    cc=root/src
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-fPIC','-shared',str(cc),'-o',str(cc.with_suffix('.so'))],check=True)
    print('Built',cc.stem,'from',hashlib.sha256(cc.read_bytes()).hexdigest())
import json
for name in ['q3_clock_s_guard_b','q3_clock_s2_exit']:
    src=root/'experiments'/name/'bases.cpp'
    folder=root/'runs'/name;folder.mkdir(parents=True,exist_ok=True)
    target=folder/'bases.so'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off','-fPIC','-shared',str(src),'-o',str(target)],check=True)
    (folder/'BUILD.json').write_text(json.dumps(dict(binary=hashlib.sha256(target.read_bytes()).hexdigest(),source=hashlib.sha256(src.read_bytes()).hexdigest())))
    print('Built',name,target.name)
