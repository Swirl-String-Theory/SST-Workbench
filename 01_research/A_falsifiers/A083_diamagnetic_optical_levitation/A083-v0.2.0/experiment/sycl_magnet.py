"""A083-v0.2.0: authenticated GPU-only native SYCL DD32 finite-face field transport.

Transport extends the instance's pinned worker protocol with command 10.
Rejects absent native XPU device; CUDA/CPU routes are NOT substitutes.
"""
from __future__ import annotations
import struct,time
from pathlib import Path
import numpy as np
from sst_falsifier import sycl_worker as sw

CMD_MAG_DD32=10

def field_intel_native_dd32(instance_root,source_nodes,queries,scale):
    root=Path(instance_root).resolve()
    src=np.ascontiguousarray(source_nodes,dtype=np.float64)
    pts=np.ascontiguousarray(queries,dtype=np.float64)
    if src.ndim!=2 or src.shape[1]!=4 or pts.ndim!=2 or pts.shape[1]!=3:
        raise ValueError('sources Nx4 and queries Mx3 are required')
    if not np.isfinite(src).all() or not np.isfinite(pts).all() or len(src)<3:
        raise ValueError('non-finite or empty magnetostatic inputs')
    proc=sw._start(root)
    dev=sw.worker_info(root)
    if not dev.get('available') or not dev.get('is_gpu') or not dev.get('dd32'):
        raise RuntimeError('Intel SYCL GPU with native DD32 worker is required')
    request_id=time.monotonic_ns() & ((1<<64)-1)
    hdr=struct.pack('<IIIIQQQdd',sw.MAGIC_REQ,sw.VERSION,CMD_MAG_DD32,0,
                    request_id,len(src),len(pts),float(scale),1.0)
    with sw._LOCK:
        if proc.poll() is not None:raise RuntimeError('native SYCL worker exited before science')
        proc.stdin.write(hdr);proc.stdin.write(src.tobytes());proc.stdin.write(pts.tobytes());proc.stdin.flush()
        rh=sw._read_exact(proc.stdout,40)
        magic,ver,status,code,rid,nbytes,kernel_ns=struct.unpack('<IIIIQQQ',rh)
        if magic!=sw.MAGIC_RES or ver!=sw.VERSION or rid!=request_id:
            raise RuntimeError('native SYCL worker protocol mismatch')
        if nbytes>8*3*len(pts)+65536:raise RuntimeError('invalid SYCL response size')
        raw=sw._read_exact(proc.stdout,nbytes)
    if status!=0:raise RuntimeError('native SYCL scientific command rejected: '+raw.decode('utf-8','replace'))
    if code!=3 or nbytes!=24*len(pts):raise RuntimeError('native SYCL returned incorrect precision or number of values')
    val=np.frombuffer(raw,dtype='<f8').reshape(-1,3).copy()
    if not np.isfinite(val).all():raise RuntimeError('nonfinite DD32 GPU output')
    from sst_falsifier.util import sha256_file
    exe=sw._exe(root)
    if not exe.exists():raise RuntimeError('GPU binary disappeared before attest')
    info={'device_name':dev.get('device_name'),'device_type':'xpu',
          'actual_backend':'sycl-native-dd32','precision':'dd32-fp32x2',
          'compiled_binary_sha256':sha256_file(exe),'native_executable':str(exe),
          'kernel_ns':int(kernel_ns),'dd32_ieee_fp64':False}
    return val,info
