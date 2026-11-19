#!/usr/bin/env python3
"""Build the optional A080 C++/SYCL DD32 Euler research executable.

No autoinstall, no opaque binary, no fallback, no Framework-worker identity.
Requires an Intel oneAPI DPC++ compiler ('icx' or 'icpx') in the current
Windows shell (normally initialized by Intel oneAPI setvars.bat).
"""
from __future__ import annotations
import argparse,hashlib,json,os,platform,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'native'/'sycl'/'a080_native_dd32_euler.cpp'
BINARY=ROOT/'native'/'sycl'/('a080_native_dd32_euler.exe' if os.name=='nt' else 'a080_native_dd32_euler')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def find_compiler():return next((shutil.which(x) for x in ('icx','icpx','dpcpp') if shutil.which(x)),None)
def main(argv=None):
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--probe-only',action='store_true')
 ap.add_argument('--force',action='store_true')
 args=ap.parse_args(argv)
 found=find_compiler()
 if not found:
  print(json.dumps({'status':'BLOCKED','reason':'ONEAPI_DPCPP_COMPILER_MISSING',
   'hint':'Open an Intel oneAPI command prompt (or call setvars.bat), then rerun.',
   'native_sycl_executed':False},indent=2));return 3
 if args.probe_only:
  print(json.dumps({'status':'COMPILER_FOUND_NOT_SCIENCE_EXECUTED','compiler':found,
    'source_sha256':sha(SOURCE),'dd32_arithmetic_sha256':sha(SOURCE.with_name('dd32_math.hpp')),'native_sycl_executed':False},indent=2));return 0
 if BINARY.exists() and not args.force:
  print('REFUSED: create-only native binary already present; pass --force to rebuild.');return 4
 # Disable aggressive reassociation/fast-math: DD32 error-free transforms rely on rounding semantics.
 cmd=[found,'-fsycl','-std=c++17','-O3','-fno-fast-math','-fno-unsafe-math-optimizations',
      str(SOURCE),'-o',str(BINARY)]
 run=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,errors='replace')
 print(run.stdout[-8000:]);print(run.stderr[-12000:],file=sys.stderr)
 if run.returncode or not BINARY.is_file():
  print(json.dumps({'status':'BUILD_FAILED','returncode':run.returncode,'science_executed':False},indent=2));return 5
 proof=subprocess.run([str(BINARY),'--probe'],capture_output=True,text=True,errors='replace',timeout=45)
 info={'schema':'A080-NATIVE-SYCL-DD32-BUILD-1','status':'BUILD_WITH_DEVICE_PROBE_PASS' if proof.returncode==0 else 'PROBE_FAILED',
       'source_sha256':sha(SOURCE),'dd32_arithmetic_sha256':sha(SOURCE.with_name('dd32_math.hpp')),'binary_sha256':sha(BINARY),'binary':str(BINARY),
       'compiler':found,'compiler_argv':cmd,'probe_stdout':proof.stdout[-3000:],'probe_stderr':proof.stderr[-3000:],
       'native_science_executed':False,'framework_native_worker_attested':False}
 (ROOT/'native'/'sycl'/'BUILD_RECEIPT.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
 print(json.dumps(info,indent=2))
 return 0 if proof.returncode==0 else 6
if __name__=='__main__':raise SystemExit(main())
