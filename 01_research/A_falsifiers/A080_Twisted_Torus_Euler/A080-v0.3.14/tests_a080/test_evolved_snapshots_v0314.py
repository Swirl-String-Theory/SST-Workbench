"""A080-v0.3.14 snapshot contract tests; CPU-only, no fake GPU PASS."""
from __future__ import annotations
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
from experiment.euler_twist import EulerFFT,base_components
from experiment.evolved_vorticity_winding_v0314 import (parse_snapshot_times,load_velocity,
    validate_receipts,trace_evolved_snapshots,sha256_file)
import run_native_sycl_dd32 as launcher


def test_requested_times_strict_and_bounded():
    assert parse_snapshot_times('0,0.035,0.14',.14)==[0,.035,.14]
    assert parse_snapshot_times('',.14)==[]
    for value in ('0,0','0.1,0.02','0.3','nan','-0.01','inf','0,', '0.1,0.1'):
        with pytest.raises(ValueError):parse_snapshot_times(value,.14)


def test_launch_requires_explicit_snapshots_and_expense_gate():
    a=launcher.parse(['--N','128','--t-end','0.14','--snapshot-times','0,0.035,0.14'])
    with pytest.raises(ValueError,match='allow-expensive'):launcher.check(a)
    a=launcher.parse(['--N','32','--with-evolved-winding'])
    with pytest.raises(ValueError,match='REQUIRES_SNAPSHOT'):launcher.check(a)
    a=launcher.parse(['--N','32','--bundle-snapshots'])
    with pytest.raises(ValueError,match='BUNDLING_REQUIRES'):launcher.check(a)


def fixture_snapshot(tmp_path):
    N=16;box=3.2
    f=EulerFFT(N,box)
    u0,u1,_=base_components(f,2,3,77/500,.12,64)
    input_fields=np.concatenate([np.moveaxis(x,3,0).ravel() for x in (u0,u1)]+[np.zeros(3*N**3)]).astype('<f8')
    cfg={'N':N,'box':box,'n_values':[0,1],'p':2,'q':3,'b':77/500,'core':.12,
         'samples':64,'chirality':'original','t_end':.035}
    snapshots=tmp_path/'RUN-snapshots';snapshots.mkdir()
    receipts=[]
    for n in cfg['n_values']:
        fname=f'n_{n:+d}_snapshot_0.bin'
        velocity=f.ifft(f.project_hat(f.fft(u0+n*u1)))
        np.moveaxis(velocity,-1,0).astype('<f8').tofile(snapshots/fname)
        receipts.append({'n':n,'steps':0,'snapshots':[{'time':0.,'step':0,'file':fname,'max_inverse_fft_imaginary':0.}]})
    return cfg,snapshots,{'native_full_euler':True,'results':receipts},input_fields


def test_receipts_verify_exact_raw_layout_and_t0(tmp_path):
    cfg,folder,receipt,inp=fixture_snapshot(tmp_path)
    res=validate_receipts(receipt,folder,cfg,[0.],initial_input=inp)
    assert len(res['entries'])==2
    assert res['entries'][0]['relative_t0_velocity_error_vs_cpu_projected_seed']<1e-12
    assert res['scientific_status']=='UNRESOLVED_DIAGNOSTIC_ONLY'
    assert load_velocity(folder/'n_+0_snapshot_0.bin',16).shape==(16,16,16,3)


def test_fail_closed_wrong_clock_bytes_and_missing(tmp_path):
    cfg,folder,receipt,inp=fixture_snapshot(tmp_path)
    receipt['results'][1]['snapshots'][0]['time']=.035
    with pytest.raises(ValueError,match='CLOCK'):validate_receipts(receipt,folder,cfg,[0.],initial_input=inp)
    receipt['results'][1]['snapshots'][0]['time']=0.
    p=folder/'n_+1_snapshot_0.bin'
    p.write_bytes(p.read_bytes()[:-8])
    with pytest.raises(ValueError,match='WRONG_BYTES'):validate_receipts(receipt,folder,cfg,[0.],initial_input=inp)


def test_retrace_altered_snapshot_sha_fails_and_does_not_certify(tmp_path):
    cfg,folder,receipt,inp=fixture_snapshot(tmp_path)
    manifest=validate_receipts(receipt,folder,cfg,[0.],initial_input=inp)
    result=trace_evolved_snapshots(manifest,folder,cfg,passes=1,seed_angles=2,
                   seed_radius_fractions=(.45,),interp_order=1,max_steps=15)
    assert result['scientific_status']=='UNRESOLVED'
    assert result['material_tube_or_closed_knot_certified'] is False
    assert result['time_slices'][0]['fields'][0]['vortex_core_centerline_tracked'] is False
    p=folder/'n_+0_snapshot_0.bin';p.write_bytes(p.read_bytes()[:-1]+b'X')
    with pytest.raises(ValueError,match='SHA256_CHANGED'):
        trace_evolved_snapshots(manifest,folder,cfg,passes=1,seed_angles=2,
                   seed_radius_fractions=(.45,),interp_order=1,max_steps=15)


def test_native_kernel_hook_is_real_inverse_gpu_fft():
    root=Path(__file__).resolve().parents[1]
    cpp=(root/'native/sycl/a080_native_dd32_euler.cpp').read_text()
    assert 'fft3(state,rv.p,work.p,true)' in cpp
    assert 's.save_velocity_snapshot(ref' in cpp
    assert 'SNAPSHOTS_MISSING_AT_REQUESTED_TIMES' in cpp
    assert 'SNAPSHOT_ATOMIC_RENAME_FAILED' in cpp
    assert 'SNAPSHOT_TIMES_MUST_ASCEND_AND_LIE_IN_0_TO_TEND' in cpp
