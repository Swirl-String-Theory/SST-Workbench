#!/usr/bin/env python3
"""Isolated Windows GPU Python environment manager (no silent CPU fallback).

Derived from the environment resolution strategy in
EulerTrajectoryResolutionGenerator v0.3.0, but unlike that resolver this tool
can actually create and verify a new virtual environment. No science claims.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import threading
import time
import tomllib

SCHEMA = 'SST-GPU-ENV-BOOTSTRAP-1'
# Reference versions observed working in the project on 2026-10-30.
PROFILES = {
    'intel': {'python': '3.14', 'torch': '2.12.1+xpu', 'index': 'https://download.pytorch.org/whl/xpu', 'api': 'xpu'},
    'cuda': {'python': '3.13', 'torch': '2.7.1+cu126', 'index': 'https://download.pytorch.org/whl/cu126', 'api': 'cuda'},
}
CORE = ('numpy>=2.0,<3', 'scipy>=1.11', 'pytest>=8,<10',
        'pybind11>=3,<4', 'setuptools>=70', 'wheel>=0.44', 'reportlab>=4,<6')

class EnvError(RuntimeError):
    pass

def run(args, **kwargs):
    return subprocess.run([str(x) for x in args], capture_output=True, text=True,
                          timeout=kwargs.pop('timeout', 180), **kwargs)

def provider_from_instance(path: Path):
    with (path / 'falsifier.toml').open('rb') as fp:
        config = tomllib.load(fp)
    profile = str(config.get('falsifier', {}).get('profile', ''))
    # A template may store the profile elsewhere; provider is authoritative.
    provider = config.get('gpu', {}).get('provider', 'intel')
    if provider not in PROFILES:
        raise EnvError('Invalid GPU provider in falsifier.toml: ' + str(provider))
    return provider

def root_for_env(workbench=None):
    if workbench:
        root = Path(workbench).resolve()
        if not root.is_dir():
            raise EnvError('Workbench/environment root is not a directory: ' + str(root))
        return root
    if os.environ.get('SST_WORKBENCH_ROOT'):
        return root_for_env(os.environ['SST_WORKBENCH_ROOT'])
    if os.name == 'nt':
        local = os.environ.get('LOCALAPPDATA')
        if not local:
            raise EnvError('LOCALAPPDATA missing; provide --workbench')
        return Path(local) / 'SST' / 'gpu-envs'
    return Path.home() / '.cache' / 'sst-falsifier' / 'gpu-envs'

def env_python(env: Path):
    return env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')

def env_candidates(provider,root,allow_legacy=True):
    home = Path(root).resolve()
    paths = [home / ('.venv-sst-falsifier-'+provider)]
    if allow_legacy and (os.environ.get('SST_WORKBENCH_ROOT') or root):
        paths += [home / ('.venv-a075-xpu' if provider == 'intel' else '.venv-sst-cuda126')]
    return paths

def inspect_python(path,provider,*,torch_required=True):
    if not Path(path).is_file():
        return {'ok': False, 'reason': 'python executable absent', 'path': str(path)}
    code = "\n".join([
        "import sys,json,importlib.util",
        "r={'version':list(sys.version_info[:3]),'bits':64 if sys.maxsize>2**32 else 32}",
        "for name in ('numpy','scipy','pytest','pybind11','reportlab','torch'): r[name]=bool(importlib.util.find_spec(name))",
        "if r['torch']:",
        " import torch",
        " r['torch_version']=torch.__version__",
        " r['torch_cuda']=getattr(torch.version,'cuda',None)",
        " r['torch_xpu']=getattr(torch.version,'xpu',None)",
        " r['device_available']=bool(torch.xpu.is_available() if sys.argv[1]=='intel' and hasattr(torch,'xpu') else torch.cuda.is_available() if sys.argv[1]=='cuda' else False)",
        "else:r['device_available']=False",
        "print(json.dumps(r))"
    ])
    try:
        cp = run([path, '-c', code, provider], timeout=120)
        if cp.returncode:
            raise EnvError((cp.stderr or cp.stdout)[-1500:])
        data = json.loads(cp.stdout.strip().splitlines()[-1])
        major_minor = '.'.join(str(x) for x in data['version'][:2])
        req = PROFILES[provider]
        required = ('numpy','scipy','pytest','pybind11','reportlab')
        errors = []
        if data['bits'] != 64: errors.append('not 64-bit Python')
        if major_minor != req['python']: errors.append('Python '+major_minor+' != tested '+req['python'])
        for name in required:
            if not data.get(name): errors.append('missing '+name)
        if torch_required:
            if not data.get('torch'):errors.append('missing torch')
            if not data.get('device_available'):errors.append(provider+' device not available')
            if provider == 'intel' and not data.get('torch_xpu'):
                errors.append('not an Intel XPU torch wheel')
            if provider == 'cuda' and not data.get('torch_cuda'):
                errors.append('not a CUDA torch wheel')
        return {'ok': not errors, 'errors': errors, 'path':str(path),'evidence':data}
    except (OSError, subprocess.TimeoutExpired, ValueError, EnvError) as exc:
        return {'ok':False,'path':str(path),'reason':str(exc)}

def find_launcher(version):
    if os.name == 'nt':
        # Version-specific Windows py.exe prevents accidental cross-ABI selection.
        launcher = shutil.which('py')
        if not launcher:raise EnvError('Python launcher py.exe not installed')
        cmd=[launcher,'-'+version]
    else:
        executable=shutil.which('python'+version)
        if not executable:raise EnvError('Python '+version+' not installed')
        cmd=[executable]
    cp=run([*cmd,'-c','import sys;print(".".join(map(str,sys.version_info[:2])))'])
    if cp.returncode or cp.stdout.strip()!=version:
        raise EnvError('Python '+version+' not available (do not use a different ABI)')
    return cmd

def emit_activation(path,exe,provider,verified):
    # Windows CMD files are executable source; prohibit interpolation metacharacters.
    for field in (str(path),str(exe),provider):
        if any(c in field for c in ('%', '!', '"', '\n', '\r')):
            raise EnvError('Unsafe character in activation file path/value')
    target=Path(path)
    target.parent.mkdir(parents=True,exist_ok=True)
    payload='@echo off\nset "SST_PYTHON='+str(exe)+'"\nset "SST_GPU_LANE='+provider+'"\nset "SST_GPU_ENV_VERIFIED='+str(int(verified))+'"\n'
    target.write_text(payload,encoding='utf-8')

def create_env(provider, env, *, torch=True):
    req = PROFILES[provider]
    launcher=find_launcher(req['python'])
    if env.exists():
        raise EnvError('Target GPU environment exists but is not qualified; refusing to mutate: '+str(env))
    env.parent.mkdir(parents=True,exist_ok=True)
    cp=run([*launcher,'-m','venv',str(env)],timeout=180)
    if cp.returncode:raise EnvError('venv creation failed: '+(cp.stderr or cp.stdout)[-2000:])
    py=env_python(env)
    def install(args):
        label = ('PyTorch GPU wheel' if args and args[0]=='--index-url' else 'core packages')
        cmd = [str(py),'-m','pip','install','--disable-pip-version-check',*args]
        print('[SST][GPU_ENV] installing '+label+' ...',flush=True)
        # Streaming pip output plus a timer heartbeat, even during long native wheel downloads.
        done = threading.Event()
        begun = time.monotonic()
        def heartbeat():
            while not done.wait(15):
                print('[SST][GPU_ENV][HEARTBEAT] '+label+' elapsed=%.0fs' % (time.monotonic()-begun),flush=True)
        thread = threading.Thread(target=heartbeat,daemon=True);thread.start()
        history=[]
        try:
            with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1) as proc:
                assert proc.stdout is not None
                for line in proc.stdout:
                    line=line.rstrip()
                    if line:
                        print('[SST][PIP] '+line,flush=True)
                        history.append(line)
                        if len(history)>80:history.pop(0)
                code=proc.wait(timeout=1800)
                if code!=0:raise EnvError('pip '+label+' failed: '+ '\n'.join(history[-20:])[-3000:])
        finally:
            done.set();thread.join(timeout=1)
    install(list(CORE))
    if torch:
        # Never install an unqualified CPU torch wheel. Explicit wheel index required.
        install(['--index-url',req['index'], 'torch=='+req['torch']])
    return py

def selected_env(args):
    provider=args.provider
    if provider=='auto':
        if not args.instance:raise EnvError('auto requires --instance')
        provider=provider_from_instance(Path(args.instance))
    if provider not in PROFILES:raise EnvError('Unknown GPU provider')
    root = root_for_env(args.workbench)
    # The per-user cache root may not exist until first creation.
    if args.workbench is None and not os.environ.get('SST_WORKBENCH_ROOT'):
        root.mkdir(parents=True,exist_ok=True)
    candidates = ([Path(args.env).resolve()] if args.env else
                  env_candidates(provider, root, allow_legacy=True))
    for directory in candidates:
        py=env_python(directory)
        evidence=inspect_python(py,provider)
        if evidence['ok']:
            return provider, directory, py, evidence, False
    if args.no_create:
        raise EnvError('No qualified '+provider+' GPU environment found; refusing CPU/FP32 fallback')
    target = candidates[0]
    if target.exists():
        raise EnvError('Managed environment exists but is not qualified; inspect before retry: '+str(target))
    py=create_env(provider,target)
    evidence=inspect_python(py,provider)
    if not evidence['ok']:
        raise EnvError('Created environment not device-qualified: '+json.dumps(evidence))
    return provider,target,py,evidence,True

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['plan','ensure','verify'])
    ap.add_argument('--provider',choices=['intel','cuda','auto'],default='auto')
    ap.add_argument('--instance',type=Path)
    ap.add_argument('--workbench',type=Path)
    ap.add_argument('--env',type=Path,help='Explicit managed venv; never mutates preexisting invalid environments')
    ap.add_argument('--no-create',action='store_true')
    ap.add_argument('--activation',type=Path,help='Write CMD activation in a temporary location outside frozen instance')
    args=ap.parse_args(argv)
    try:
        if args.command == 'plan':
            provider = provider_from_instance(args.instance) if args.provider=='auto' and args.instance else args.provider
            if provider not in PROFILES:raise EnvError('Specify provider or --instance')
            root=root_for_env(args.workbench)
            res={'schema':SCHEMA,'status':'PLAN_ONLY','provider':provider,'python':PROFILES[provider]['python'],
                 'candidates':[str(p) for p in env_candidates(provider,root)],'wheel_index':PROFILES[provider]['index'],
                 'torch_version':PROFILES[provider]['torch'],'network_install':True,'mutated':False,
                 'note':'Native CUDA nvcc / Intel oneAPI compiler and drivers must be installed separately.'}
        else:
            if args.command=='verify':args.no_create=True
            provider, directory, py, evidence, created = selected_env(args)
            res={'schema':SCHEMA,'status':'GPU_ENV_READY','provider':provider,
                 'python':str(py),'env_path':str(directory),'created':created,
                 'device_verified':True,'gpu_precision':'dd32' if provider=='intel' else 'float64',
                 'evidence':evidence['evidence'],'science_executed':False}
            if args.activation:emit_activation(args.activation,py,provider,True)
        print(json.dumps(res,indent=2,sort_keys=True))
        return 0
    except (EnvError, OSError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({'schema':SCHEMA,'status':'BLOCKED','reason':str(exc),'science_executed':False}),file=sys.stderr)
        return 2

if __name__=='__main__':raise SystemExit(main())
