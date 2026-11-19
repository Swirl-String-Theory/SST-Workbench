"""A083 native C++17 control, with explicit Windows MSVC discovery.

Independent CPU parity only; NOT Framework-certified GPU science.
"""
from __future__ import annotations
import hashlib, json, os, platform, shutil, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'native_ext'/'a083_cpp_reference.cpp'
OUT=ROOT.parent/'A083-v0.1.3-outputs'/'cpp'
EXE=OUT/('a083_cpp_reference.exe' if os.name=='nt' else 'a083_cpp_reference')

def _find_vsdevcmd():
    if os.name!='nt':return None
    pf=os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)')
    vswhere=Path(pf)/'Microsoft Visual Studio'/'Installer'/'vswhere.exe'
    roots=[]
    if vswhere.is_file():
        result=subprocess.run([str(vswhere),'-latest','-products','*',
                  '-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                  '-property','installationPath'],capture_output=True,text=True)
        if result.returncode==0 and result.stdout.strip():roots.append(Path(result.stdout.strip()))
    for base in [os.environ.get('ProgramFiles',r'C:\Program Files'),pf]:
        root=Path(base)/'Microsoft Visual Studio'
        if root.is_dir():roots.extend(root.glob('*/*'))
    for root in roots:
        vc=root/'Common7'/'Tools'/'VsDevCmd.bat'
        if vc.is_file():return vc
    return None

def _compile():
    custom=os.environ.get('CXX','').strip().strip('"')
    cl=shutil.which('cl')
    gxx=shutil.which('g++') or shutil.which('clang++')
    devcmd=None
    if custom:
        path=shutil.which(custom) or (custom if Path(custom).is_file() else None)
        if not path:raise RuntimeError(f'CXX={custom!r} does not exist. Set CXX to a valid compiler or install MSVC Build Tools.')
        use_msvc=Path(path).stem.lower()=='cl'
        compiler=path
    elif cl:
        use_msvc=True;compiler=cl
    elif os.name=='nt' and (devcmd:=_find_vsdevcmd()):
        use_msvc=True;compiler='cl'
    elif gxx:
        use_msvc=False;compiler=gxx
    else:
        raise RuntimeError('No C++17 compiler found. Install Visual Studio 2022 Build Tools (Desktop development with C++), '
                           'then use an x64 Native Tools Command Prompt, or install g++ and set CXX.')
    OUT.mkdir(parents=True,exist_ok=True)
    if use_msvc:
        args=['cl','/nologo','/O2','/std:c++17','/EHsc',str(SRC),'/Fe:'+str(EXE)]
        if devcmd is None:
            build=subprocess.run([str(compiler),*args[1:]],cwd=OUT,capture_output=True,text=True)
        else:
            with tempfile.TemporaryDirectory(prefix='a083_msvc_') as tmp:
                bat=Path(tmp)/'compile_a083.cmd'
                bat.write_text('@echo off\ncall "'+str(devcmd)+'" -arch=amd64 >nul\n'
                       'if errorlevel 1 exit /b 11\n'+' '.join('"'+str(x)+'"' for x in args)+'\nexit /b %ERRORLEVEL%\n',encoding='utf8')
                build=subprocess.run(['cmd.exe','/d','/c',str(bat)],cwd=OUT,capture_output=True,text=True)
        cmd_desc='MSVC '+('via '+str(devcmd) if devcmd else 'already initialized')
    else:
        args=[str(compiler),'-std=c++17','-O2','-Wall','-Wextra',str(SRC),'-o',str(EXE)]
        build=subprocess.run(args,cwd=OUT,capture_output=True,text=True)
        cmd_desc='GNU/Clang C++17 '+str(compiler)
    if build.returncode:
        raise RuntimeError(f'C++ compile exit={build.returncode}; stdout:\n{build.stdout[-4000:]}\nstderr:\n{build.stderr[-4000:]}')
    if not EXE.is_file():raise RuntimeError('Compiler reported success, but output executable is missing: '+str(EXE))
    return cmd_desc, args

def main():
    ref_path=ROOT.parent/'A083-v0.1.3-outputs'/'reference'/'REFERENCE_RESULTS.json'
    if not ref_path.is_file():
        raise RuntimeError('Python baseline is missing. First run run_a083_reference.cmd; then rerun this C++ control.')
    desc,cmd=_compile()
    result=subprocess.run([str(EXE)],capture_output=True,text=True)
    if result.returncode:raise RuntimeError('C++ executable failed: '+result.stderr[-2500:])
    o=json.loads(result.stdout)
    import numpy as np
    sys.path.insert(0,str(ROOT))
    from experiment.magnetostatics import field_numpy,config_objects
    cfg_path=ROOT/'configs'/'baseline.json'
    cfg=json.loads(cfg_path.read_text(encoding='utf8'))
    m,_=config_objects(cfg)
    field=np.array(o['sample_B_T'])
    expected=field_numpy([[.001,-.00045,.0007]],m,24)[0]
    o['field_relative_l2']=float(np.linalg.norm(field-expected)/max(np.linalg.norm(expected),1e-30))
    ref=json.loads(ref_path.read_text(encoding='utf8'))
    o['equilibrium_relative_error']=abs(o['z_eq_m']-ref['equilibrium_z_m'])/ref['equilibrium_z_m']
    o['compiler_identity']=desc
    o['compiler_command']=cmd
    o['source_sha256']=hashlib.sha256(SRC.read_bytes()).hexdigest()
    o['binary_sha256']=hashlib.sha256(EXE.read_bytes()).hexdigest()
    o['config_sha256']=hashlib.sha256(cfg_path.read_bytes()).hexdigest()
    o['parity_status']='PASS_CPU_NUMERICAL_DIAGNOSTIC' if o['field_relative_l2']<1e-9 and o['equilibrium_relative_error']<1e-4 else 'FAIL_CPU_PARITY'
    (OUT/'CPP_RESULTS.json').write_text(json.dumps(o,indent=2)+'\n',encoding='utf8')
    print(json.dumps({k:o[k] for k in ('z_eq_m','field_relative_l2','equilibrium_relative_error','compiler_identity','parity_status')},indent=2))
    return 0 if o['parity_status']=='PASS_CPU_NUMERICAL_DIAGNOSTIC' else 3

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as ex:
        print('CPP_NOT_EXECUTED:',type(ex).__name__,str(ex),file=sys.stderr)
        sys.exit(4)
