"""Build and execute independent C++17 numerical control; no simulated backend status."""
import hashlib,json,os,platform,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'native_ext'/'a083_cpp_reference.cpp'
OUT=ROOT.parent/'A083-v0.1.0-outputs'/'cpp'
OUT.mkdir(parents=True,exist_ok=True)
exe=OUT/('a083_cpp_reference.exe' if os.name=='nt' else 'a083_cpp_reference')
cxx=os.environ.get('CXX') or ('cl' if os.name=='nt' else 'g++')
if cxx=='cl':cmd=['cl','/nologo','/O2','/std:c++17','/EHsc',str(SRC),'/Fe:'+str(exe)]
else:cmd=[cxx,'-std=c++17','-O2','-Wall','-Wextra',str(SRC),'-o',str(exe)]
try:
 b=subprocess.run(cmd,capture_output=True,text=True,check=True)
 r=subprocess.run([str(exe)],capture_output=True,text=True,check=True)
 o=json.loads(r.stdout)
 o['compiler_command']=cmd
 o['compiler_version']=subprocess.run([cxx,'--version'] if cxx!='cl' else ['cl'],capture_output=True,text=True).stdout[:200]
 o['source_sha256']=hashlib.sha256(SRC.read_bytes()).hexdigest()
 o['binary_sha256']=hashlib.sha256(exe.read_bytes()).hexdigest()
 import numpy as np
 sys.path.insert(0,str(ROOT))
 from experiment.magnetostatics import field_numpy,config_objects
 cfg=json.loads((ROOT/'configs'/'baseline.json').read_text())
 m,_=config_objects(cfg)
 b=np.array(o['sample_B_T']);bp=field_numpy([[.001,-.00045,.0007]],m,24)[0]
 o['field_relative_l2']=float(np.linalg.norm(b-bp)/max(np.linalg.norm(bp),1e-30))
 ref_path=ROOT.parent/'A083-v0.1.0-outputs'/'reference'/'REFERENCE_RESULTS.json'
 if ref_path.exists():
  ref=json.loads(ref_path.read_text())
  o['equilibrium_relative_error']=abs(o['z_eq_m']-ref['equilibrium_z_m'])/ref['equilibrium_z_m']
 o['parity_status']='PASS_CPU_NUMERICAL_DIAGNOSTIC' if o['field_relative_l2']<1e-9 and o.get('equilibrium_relative_error',1.)<1e-4 else 'FAIL_CPU_PARITY'
 (OUT/'CPP_RESULTS.json').write_text(json.dumps(o,indent=2)+'\n')
 print(json.dumps({k:o[k] for k in ('z_eq_m','field_relative_l2','equilibrium_relative_error','parity_status')},indent=2))
 sys.exit(0 if o['parity_status']=='PASS_CPU_NUMERICAL_DIAGNOSTIC' else 3)
except Exception as e:
 print('CPP_NOT_EXECUTED',type(e).__name__,str(e)[:300],file=sys.stderr)
 sys.exit(4)
