"""Optional independent C++17 command-line scientific parity, not pybind11 contract.
Runs on GCC/Clang/Linux or MSVC/Windows. Does not replace GPU qualification.
"""
from __future__ import annotations
from pathlib import Path
import hashlib,subprocess,sys,json,shutil,os
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiment.ring_model import ring_state,base_circulations,evolve

def main():
    src=ROOT/'native'/'cpp'/'ring_cli.cpp'
    dest=ROOT/'build'/'a078_ring_cli.exe' if os.name=='nt' else ROOT/'build'/'a078_ring_cli'
    dest.parent.mkdir(exist_ok=True)
    if os.name=='nt' and shutil.which('cl'):
        cmd=['cl','/nologo','/std:c++17','/O2','/EHsc',str(src),'/Fe:'+str(dest)]
    elif shutil.which('c++'):
        cmd=['c++','-std=c++17','-O2',str(src),'-o',str(dest)]
    else:
        print('BLOCKED_NO_CPP_COMPILER');return 3
    p=subprocess.run(cmd,capture_output=True,text=True,cwd=src.parent)
    if p.returncode:print(p.stderr or p.stdout);return 3
    x=ring_state();g=base_circulations();T=.4;dt=.02;nseg=32;core=.16
    inp=f'{len(g)} {nseg} {core} {T} {dt}\n'+''.join(f'{R:.17g} {z:.17g} {gg:.17g}\n' for (R,z),gg in zip(x,g))
    proc=subprocess.run([str(dest)],input=inp,capture_output=True,text=True,check=True)
    native=np.array([[float(w) for w in s.split()] for s in proc.stdout.strip().splitlines()])
    ref=evolve(x,g,T,dt,nseg,core)
    abs_err=float(np.max(np.abs(native-ref)))
    rel_err=float(np.linalg.norm(native-ref)/np.linalg.norm(ref))
    obj={'backend':'independent C++17 CLI','compiled':True,'executed':True,
         'cli_binary_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),
         'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
         'max_absolute_error':abs_err,'relative_l2':rel_err,
         'parity_screening_pass':bool(rel_err<1e-11),
         'framework_pybind11_evidence':False,
         'gpu_evidence':False,'physics_qualification':False}
    target=ROOT/'development_cpp_cli_validation.json';target.write_text(json.dumps(obj,indent=2)+'\n')
    print(json.dumps(obj,indent=2))
    return 0 if obj['parity_screening_pass'] else 2
if __name__=='__main__':raise SystemExit(main())
