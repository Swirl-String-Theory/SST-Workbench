"""A080 native SYCL lane contract (no Intel GPU science claimed by these tests)."""
from __future__ import annotations
import json,os,subprocess,sys,shutil
from pathlib import Path
import numpy as np
import pytest
from experiment.growth_fit_v037 import fit_growth
from run_native_sycl_dd32 import ROOT, parse, check, run, initial

def test_cli_rejects_bad_physics():
 for flags in [['--N','48'],['--box','0'],['--n-values','+2,0'],['--n-values','0,0'],['--N','128']]:
  with pytest.raises(ValueError):check(parse(flags))
 assert check(parse(['--N','64','--n-values','0,+2']))==[0,2]

def test_input_binary_has_nine_fp64_component_arrays():
 cfg=json.loads((ROOT/'configs/full_protocol.json').read_text('utf-8'))
 cfg.update(N=16,box=5.0,core=0.25,samples=256,epsilon=1e-4,perturbation_mode='k1')
 a,geo=initial(cfg)
 assert a.dtype==np.dtype('<f8') and a.size==9*16**3
 assert np.all(np.isfinite(a)) and geo['core_cells']==pytest.approx(.8)

def test_no_cpu_fallback_when_native_binary_missing():
 env={k:v for k,v in os.environ.items() if k!='SST_NATIVE_DD32_PYTHON'}
 p=subprocess.run([sys.executable,str(ROOT/'run_native_sycl_dd32.py'),'--preflight-only'],env=env,capture_output=True,text=True,cwd=ROOT)
 # In the packaged source release, the device executable must be built by the user.
 if (ROOT/'native'/'sycl'/('a080_native_dd32_euler.exe' if os.name=='nt' else 'a080_native_dd32_euler')).exists():pytest.skip('User-built worker present')
 assert p.returncode==3 and 'BLOCKED:' in p.stderr

def test_cpp_arithmetic_smoke_if_compiler(tmp_path):
 cc=shutil.which('c++') or shutil.which('g++')
 if not cc:pytest.skip('host compiler absent (not a GPU test)')
 source=ROOT/'native/sycl/dd32_cpu_arith_smoke.cpp'
 exe=tmp_path/('smoke.exe' if os.name=='nt' else 'smoke')
 p=subprocess.run([cc,'-std=c++17','-O2',str(source),'-o',str(exe)],capture_output=True,text=True)
 assert p.returncode==0,p.stderr[-4000:]
 run=subprocess.run([str(exe)],capture_output=True,text=True)
 assert run.returncode==0,run.stderr
 assert 'DD32_CPU_ARITH_SMOKE_PASS' in run.stdout

def test_kernel_uses_compiled_sycl_and_no_torch_state():
 src=(ROOT/'native/sycl/a080_native_dd32_euler.cpp').read_text('utf-8')
 assert '#include <sycl/sycl.hpp>' in src
 assert 'sycl::local_accessor<DC' in src
 assert 'sycl::queue q' in src
 assert 'void rk4(' in src and 'void rhs(' in src
 assert 'sycl::gpu_selector_v' in src
 assert 'tensorflow' not in src and 'torch' not in src

def test_fake_worker_transport_only_not_gpu_evidence(tmp_path):
 code='''#!/usr/bin/env python3
import sys,json,pathlib
if '--probe' in sys.argv:print('{"device":"MOCK", "science_executed":false}');sys.exit(0)
p=sys.argv.index('--output')
ns=[int(x) for x in sys.argv[sys.argv.index('--n-values')+1].split(',')]
T=float(sys.argv[sys.argv.index('--t-end')+1]);times=[T*i/10 for i in range(11)]
rows=[{'n':n,'t_end':T,'steps':10,'times':times,'distance':[.0001*(__import__('math').exp((1.+n/10)*t)) for t in times],
'energy_drift_relative':0,'helicity_drift_relative':0} for n in ns]
pathlib.Path(sys.argv[p+1]).write_text(json.dumps({'schema':'A080-NATIVE-SYCL-DD32-1','native_full_euler':True,'framework_native_worker_attested':False,'results':rows,'device_name':'MOCK'}))
'''
 fake=tmp_path/'fake.py';fake.write_text(code)
 if os.name!='nt':fake.chmod(0o755)
 cfg={'N':16,'n_values':[0,2],'t_end':.035,'box':5,'core':.25,'epsilon':1e-4,'dt_max':.0035,'cfl':.12,'steps_cap':200}
 output=tmp_path/'output.json';raw=tmp_path/'input.bin';raw.write_bytes(b'')
 executable=fake if os.name!='nt' else None
 if executable is None:pytest.skip('Windows fake EXE fixture not provided')
 data,meta=run(cfg,executable,output,raw)
 assert len(data['results'])==2
 assert meta['returncode']==0
 assert fit_growth(data['results'][0]['times'],data['results'][0]['distance'],t_end=.035)['status']=='ACTUAL_COMMON_GRID_DIAGNOSTIC_VALID'
