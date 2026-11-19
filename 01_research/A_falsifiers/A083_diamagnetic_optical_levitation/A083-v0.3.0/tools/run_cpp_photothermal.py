"""Native standalone C++ photothermal science check. Does NOT certify GPU lane."""
from __future__ import annotations
import json,hashlib,os,subprocess,sys,shutil,struct
from pathlib import Path
import numpy as np
from experiment.backend_matrix import _science_inputs, reference_matrix,normalized
from tools.run_cpp_reference import _find_vsdevcmd
ROOT=Path(__file__).resolve().parents[1]

def run():
    m,g,c,mech,a,ident=_science_inputs(ROOT);out=ROOT.parent/'A083-v0.3.0-outputs'/'cpp_photothermal'
    out.mkdir(parents=True,exist_ok=True)
    src=ROOT/'native_ext'/'a083_thermal_reference.cpp'
    exe=out/('a083_thermal_reference.exe' if os.name=='nt' else 'a083_thermal_reference')
    compiler=shutil.which('cl') or shutil.which('g++') or shutil.which('clang++')
    if os.name=='nt' and compiler is None:
        vs=_find_vsdevcmd()
        if not vs:raise RuntimeError('MSVC or GNU C++17 missing: install Visual Studio C++ Build Tools')
        compile_bat=out/'_compile.cmd'
        compile_bat.write_text(f'@echo off\ncall "{vs}" -arch=amd64 >nul\nif errorlevel 1 exit /b 10\ncl /nologo /std:c++17 /O2 /EHsc "{src}" /Fe:"{exe}"\nexit /b %ERRORLEVEL%\n')
        cmd=['cmd.exe','/d','/c',str(compile_bat)]
    elif Path(compiler).stem.lower()=='cl':
        cmd=[compiler,'/nologo','/std:c++17','/O2','/EHsc',str(src),'/Fe:'+str(exe)]
    else:
        cmd=[compiler,'-std=c++17','-O2','-Wall','-Wextra',str(src),'-o',str(exe)]
    proc=subprocess.run(cmd,cwd=out,capture_output=True,text=True)
    if proc.returncode or not exe.exists():raise RuntimeError('C++ compile failed: '+proc.stdout[-3000:]+proc.stderr[-3000:])
    inp=out/'input.bin';dest=out/'output.bin'
    hdr=np.array([a['grid_n'],a['steps'],a['on_step'],a['off_step'],len(a['checkpoints'])],dtype='<i4')
    meta=np.array([a['dt'],a['diff'],a['loss_rate'],a['dx'],a['dy']],dtype='<f8')
    with inp.open('wb') as f:
        f.write(hdr.tobytes());f.write(meta.tobytes())
        for key in ['heat_source_K_s','sensitivity','K','mass_inertia','damping','baseline_residual']:
            f.write(np.ascontiguousarray(a[key],dtype='<f8').tobytes())
        f.write(np.asarray(a['checkpoints'],dtype='<i4').tobytes())
    calc=subprocess.run([str(exe),str(inp),str(dest)],capture_output=True,text=True)
    if calc.returncode or not dest.is_file():raise RuntimeError('Native C++ simulation failed: '+calc.stdout+calc.stderr)
    actual=np.fromfile(dest,dtype='<f8').reshape(len(a['checkpoints']),a['grid_n']**2+12)
    ref=reference_matrix(m,g,c,mech)
    reldiff=float(np.linalg.norm(normalized(actual,a['grid_n'])-normalized(ref,a['grid_n']))/np.linalg.norm(normalized(ref,a['grid_n'])))
    report={'schema':'A083-CPP-PHOTOTHERMAL-2','status':'PASS_NUMERIC_CPU_ONLY' if reldiff<1e-10 else 'FAIL',
      'relative_L2_normalized':reldiff,'tolerance':1e-10,
      'input_sha256':ident,'native_source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),
      'compiled_binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'compiler_command':cmd,
      'number_of_observables':int(actual.size),'gpu':'NOT_RUN'}
    (out/'CPP_PHOTOTHERMAL_PARITY.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2));return int(reldiff>=1e-10)
if __name__=='__main__':sys.exit(run())
