"""Read-only adapter: arbitrary existing NPZ -> Kelvin K01 NPZ contract.
Does not invent encounter counts or label imported data as certified Euler.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

def convert(src, dst, velocity_key, time_key, encounters_key, box_length, cutoff_k, density):
    src=Path(src);dst=Path(dst)
    if dst.exists():raise FileExistsError(f'Destination exists (create-only): {dst}')
    with np.load(src,allow_pickle=False) as data:
        for k in (velocity_key,time_key,encounters_key):
            if k not in data:raise KeyError(f'{k!r} not in source; no surrogate will be made')
        v=np.asarray(data[velocity_key])
        t=np.asarray(data[time_key],np.float64)
        encounter=np.asarray(data[encounters_key],np.int64)
    if v.ndim!=5:raise ValueError('velocity field must have five dimensions')
    if v.shape[-1]==3:pass
    elif v.shape[1]==3:v=np.moveaxis(v,1,-1)
    else:raise ValueError('Expected [T,N,N,N,3] or [T,3,N,N,N]')
    if v.shape[0]!=len(t) or len(encounter)!=len(t):raise ValueError('Time/encounter mismatch')
    if v.shape[1]!=v.shape[2] or v.shape[1]!=v.shape[3]:raise ValueError('Non-cubic grid')
    if len(t)<2 or np.any(np.diff(t)<=0):raise ValueError('Time not increasing')
    if np.any(np.diff(encounter)<0) or encounter[0]<0:raise ValueError('Encounter counter not cumulative')
    if not np.isfinite(v).all() or box_length<=0 or cutoff_k<=0 or density<=0:raise ValueError('Nonfinite data or nonpositive scales')
    dst.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(dst,velocity=v,time=t,encounter_count=encounter,
                        box_length=float(box_length),cutoff_k=float(cutoff_k),density=float(density))
    sha=lambda x:hashlib.sha256(Path(x).read_bytes()).hexdigest()
    m={'source_path':str(src),'source_sha256':sha(src),'output_sha256':sha(dst),
       'shape':list(v.shape),'time_points':len(t),'encounters_final':int(encounter[-1]),
       'warning':'Read-only field-array adapter, NOT proof of physical Euler evolution, topology, or GPU execution'}
    (dst.with_suffix('.metadata.json')).write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
    return m

def main():
    p=argparse.ArgumentParser(description='Create K01 input NPZ from actual provider export')
    p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p.add_argument('--velocity-key',default='velocity');p.add_argument('--time-key',default='time')
    p.add_argument('--encounters-key',default='encounter_count')
    p.add_argument('--box-length',type=float,required=True);p.add_argument('--cutoff-k',type=float,required=True)
    p.add_argument('--density',type=float,default=1.)
    a=p.parse_args();print(json.dumps(convert(a.input,a.output,a.velocity_key,a.time_key,a.encounters_key,
        a.box_length,a.cutoff_k,a.density),indent=2))
if __name__=='__main__':main()
