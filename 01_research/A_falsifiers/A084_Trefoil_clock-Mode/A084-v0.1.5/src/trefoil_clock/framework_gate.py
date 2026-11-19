"""Run the ORIGINAL frozen Generator v0.4.0 / Framework v1.1.2 preflight when requested.

No copies or changes to original framework source.  A framework preflight receipt
is source/technical evidence, not proof of an Euler eigenmode or CUDA/XPU parity.
"""
from __future__ import annotations
import datetime,json,os,subprocess,sys
from pathlib import Path
from .provenance import sha


def run_framework_preflight(upstream_root=None,timeout_seconds=180):
 root=upstream_root or os.environ.get('SST_EULER_GENERATOR_ROOT')
 if not root:raise RuntimeError('FRAMEWORK_PREFLIGHT_BLOCKED: SST_EULER_GENERATOR_ROOT not defined')
 root=Path(root).expanduser().resolve()
 script=root/'framework_preflight.py'
 if not script.is_file():raise RuntimeError('FRAMEWORK_PREFLIGHT_SCRIPT_MISSING: '+str(script))
 p=subprocess.run([sys.executable,str(script)],cwd=root,capture_output=True,
  text=True,errors='replace',timeout=timeout_seconds)
 outcome={'schema':'A084-FRAMEWORK-PREFLIGHT-1','framework':'1.1.2','generator':'v0.4.0',
   'performed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
   'script_sha256':sha(script),'source_root':str(root),'returncode':p.returncode,
   'stdout_tail':p.stdout[-6000:],'stderr_tail':p.stderr[-6000:],
   'status':'PASS_TECHNICAL_ONLY' if p.returncode==0 else 'FAIL',
   'is_scientific_euler_evidence':False}
 if p.returncode:raise RuntimeError('FRAMEWORK_PREFLIGHT_FAILED '+json.dumps(outcome))
 return outcome
