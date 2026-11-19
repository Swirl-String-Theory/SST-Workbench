"""A083 v0.3.1 native Intel Arc DD32 photothermal+6DOF transport.
No fallback to CPU, torch-XPU or FP32 is admitted.
"""
from __future__ import annotations
import struct,time
from pathlib import Path
import numpy as np
from sst_falsifier import sycl_worker as sw
CMD_THERMAL_DD32=11

def run_gpu(root, inp):
    root=Path(root).resolve()
    dev=sw.worker_info(root)
    if not dev.get('is_gpu') or not dev.get('dd32') or not dev.get('available'):
        raise RuntimeError('physical Intel SYCL DD32 GPU unavailable')
    proc=sw._start(root)
    n=inp['grid_n']**2; m=len(inp['checkpoints'])
    meta=np.ascontiguousarray([inp['diff'],inp['loss_rate'],inp['dx'],inp['dy'],inp['dt'],
       inp['steps'],inp['on_step'],inp['off_step']],dtype='<f8')
    arrays=[meta,inp['heat_source_K_s'],inp['sensitivity'],inp['K'],inp['mass_inertia'],
            inp['damping'],inp['baseline_residual'],np.asarray(inp['checkpoints'],dtype=float)]
    payload=b''.join(np.ascontiguousarray(a,dtype='<f8').tobytes() for a in arrays)
    request_id=time.monotonic_ns() & ((1<<64)-1)
    hdr=struct.pack('<IIIIQQQdd',sw.MAGIC_REQ,sw.VERSION,CMD_THERMAL_DD32,0,request_id,n,m,inp['dt'],1.0)
    with sw._LOCK:
        if proc.poll() is not None:raise RuntimeError('native GPU worker exited')
        proc.stdin.write(hdr);proc.stdin.write(payload);proc.stdin.flush()
        rh=sw._read_exact(proc.stdout,40)
        magic,ver,status,code,rid,nbytes,kernel_ns=struct.unpack('<IIIIQQQ',rh)
        if magic!=sw.MAGIC_RES or ver!=sw.VERSION or rid!=request_id:raise RuntimeError('SYCL protocol mismatch')
        if nbytes>8*m*(n+12)+65536:raise RuntimeError('GPU response too large')
        raw=sw._read_exact(proc.stdout,nbytes)
    if status!=0:raise RuntimeError('GPU science failed: '+raw.decode('utf8','replace'))
    if code!=3 or nbytes!=8*m*(n+12):raise RuntimeError('not DD32 or unexpected shape')
    out=np.frombuffer(raw,dtype='<f8').reshape(m,n+12).copy()
    if not np.isfinite(out).all():raise RuntimeError('nonfinite GPU observables')
    from sst_falsifier.util import sha256_file
    exe=sw._exe(root)
    return out,{'actual_backend':'sycl-native-dd32','precision':'dd32-fp32x2',
       'device_name':dev.get('device_name'), 'device_type':'xpu',
       'compiled_binary_sha256':sha256_file(exe),'native_executable':str(exe),
       'kernel_ns':int(kernel_ns),'ieee_fp64':False,
       'scope':'native 2D heat finite-volume + local force/torque coupling + 6DOF small-angle dynamics'}
