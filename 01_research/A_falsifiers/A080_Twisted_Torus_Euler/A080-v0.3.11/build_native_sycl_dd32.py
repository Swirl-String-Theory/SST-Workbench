#!/usr/bin/env python3
"""Windows oneAPI C++/SYCL toolchain-build validation, then optional native DD32 build.

Release v0.3.10: the v0.3.9 icx -fsycl driver may compile host C++
with exceptions disabled. We probe a genuine SYCL compilation that also
uses host try/throw/catch, then build with explicit Windows /EHsc semantics.
The executable must probe Intel GPU successfully before publication.
No CPU or PyTorch science fallback.
"""
from __future__ import annotations
import argparse,hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'native'/'sycl'/'a080_native_dd32_euler.cpp'
BINARY=ROOT/'native'/'sycl'/('a080_native_dd32_euler.exe' if os.name=='nt' else 'a080_native_dd32_euler')


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def compilers(platform_name=None):
    """Prefer Windows C++-compatible icx-cl; never silently use a CPU compiler."""
    names=('icx-cl','icx','icpx') if (platform_name or os.name)=='nt' else ('icpx','icx')
    return [(n,p) for n in names if (p:=shutil.which(n))]

def command(driver_name,driver,source,output,platform_name=None):
    """Build the SYCL device kernel and the C++ host with exceptions enabled."""
    driver= str(driver);source=str(source);output=str(output)
    if (platform_name or os.name)=='nt':
        if driver_name=='icx-cl':
            # MSVC syntax: /EHsc permits host throw/try/catch. /fp:precise
            # prevents permissive fast-math reassociation in DD32 arithmetic.
            return [driver,'-fsycl','/std:c++17','/O2','/EHsc','/fp:precise',source,'/Fe'+output]
        return [driver,'-fsycl','-std=c++17','-O2','-fno-fast-math','/EHsc',source,'-o',output]
    return [driver,'-fsycl','-std=c++17','-O2','-fno-fast-math','-fexceptions',source,'-o',output]

CANARY=r"""#include <sycl/sycl.hpp>
#include <stdexcept>
int host_exceptions() {
  try { throw std::runtime_error("A080_HOST_EXCEPTION_CANARY"); }
  catch (const std::exception&) { return 0; }
}
int main() {
  sycl::queue q(sycl::default_selector_v);
  q.submit([&](sycl::handler& h) { h.single_task([=] {}); });
  return host_exceptions();
}
"""

def compile_cmd(cmd):
    try:
        p=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,errors='replace',timeout=150)
        return {'returncode':p.returncode,'stderr':p.stderr[-9000:],'stdout':p.stdout[-4000:]}
    except (OSError,subprocess.TimeoutExpired) as e:
        return {'returncode':-1,'stderr':type(e).__name__+': '+str(e),'stdout':''}

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--probe-only',action='store_true',help='Detect Intel toolchain; does not compile or execute')
    ap.add_argument('--toolchain-check',action='store_true',help='Compile a SYCL C++ exception canary; no scientific GPU execution')
    ap.add_argument('--force',action='store_true',help='Explicitly replace a previous local binary after successful build/device probe')
    args=ap.parse_args(argv)
    avail=compilers()
    if not avail:
        print(json.dumps({'status':'BLOCKED','reason':'ONEAPI_DPCPP_COMPILER_MISSING',
          'hint':'call "C:\\Program Files (x86)\\Intel\\oneAPI\\setvars.bat"','science_executed':False},indent=2));return 3
    if args.probe_only:
        print(json.dumps({'status':'COMPILER_FOUND_NOT_SCIENCE_EXECUTED','compilers':avail,
          'source_sha256':sha(SOURCE),'dd32_arithmetic_sha256':sha(SOURCE.with_name('dd32_math.hpp')),
          'native_sycl_executed':False},indent=2));return 0
    if BINARY.exists() and not args.force and not args.toolchain_check:
        print('REFUSED: create-only native binary already present; pass --force to rebuild.');return 4
    records=[]
    with tempfile.TemporaryDirectory(prefix='a080_sycl_compile_') as td:
        temp=Path(td)
        canary_src=temp/'exception_sycl_canary.cpp'
        canary_src.write_text(CANARY,encoding='utf-8')
        chosen=None
        for name,driver in avail:
            canary_exe=temp/('sycl_canary.exe' if os.name=='nt' else 'sycl_canary')
            argv0=command(name,driver,canary_src,canary_exe)
            probe=compile_cmd(argv0)
            records.append({'driver_name':name,'compiler':driver,'canary_argv':argv0,
                            'returncode':probe['returncode'],'stderr':probe['stderr']})
            if probe['returncode']==0 and canary_exe.is_file():
                chosen=(name,driver)
                break
        if not chosen:
            report={'status':'TOOLCHAIN_EXCEPTION_CANARY_FAILED','science_executed':False,
                    'toolchain_checks':records,'hint':'Confirm Windows icx-cl supports /EHsc and -fsycl.'}
            print(json.dumps(report,indent=2));return 5
        if args.toolchain_check:
            print(json.dumps({'status':'SYCL_HOST_EXCEPTION_TOOLCHAIN_COMPILE_PASS','science_executed':False,
                              'selected_compiler':chosen[1],'checks':records},indent=2));return 0
        # Stage the new artifact, avoiding stale binary reuse on compile/probe failure.
        staged=temp/('a080_native_dd32_euler.exe' if os.name=='nt' else 'a080_native_dd32_euler')
        cmd=command(chosen[0],chosen[1],SOURCE,staged)
        build=compile_cmd(cmd)
        if build['returncode'] or not staged.is_file():
            print(json.dumps({'status':'SOURCE_BUILD_FAILED','returncode':build['returncode'],
              'compiler_argv':cmd,'stderr':build['stderr'],'stdout':build['stdout'],
              'native_science_executed':False},indent=2));return 6
        try:
            proof=subprocess.run([str(staged),'--probe'],capture_output=True,text=True,errors='replace',timeout=45)
        except (OSError,subprocess.TimeoutExpired) as e:
            print(json.dumps({'status':'DEVICE_PROBE_FAILED','reason':str(e),
                              'native_science_executed':False},indent=2));return 7
        if proof.returncode!=0:
            print(json.dumps({'status':'DEVICE_PROBE_FAILED','returncode':proof.returncode,
                              'stdout':proof.stdout[-2000:],'stderr':proof.stderr[-2000:],
                              'native_science_executed':False},indent=2));return 7
        digest=sha(staged)
        # Publish the binary only after source compilation and GPU probe pass.
        os.replace(staged,BINARY)
        info={'schema':'A080-NATIVE-SYCL-DD32-BUILD-2','status':'BUILD_WITH_DEVICE_PROBE_PASS',
              'source_sha256':sha(SOURCE),
              'dd32_arithmetic_sha256':sha(SOURCE.with_name('dd32_math.hpp')),
              'binary_sha256':digest,'binary':str(BINARY),
              'compiler':chosen[1],'compiler_argv':cmd,'toolchain_checks':records,
              'probe_stdout':proof.stdout[-3000:],'probe_stderr':proof.stderr[-3000:],
              'native_science_executed':False,'framework_native_worker_attested':False}
        (ROOT/'native'/'sycl'/'BUILD_RECEIPT.json').write_text(json.dumps(info,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(info,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
