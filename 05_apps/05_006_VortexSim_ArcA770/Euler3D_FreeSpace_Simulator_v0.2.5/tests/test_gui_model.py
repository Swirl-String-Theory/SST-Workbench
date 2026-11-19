from __future__ import annotations
import json
import numpy as np
import pytest
import free_euler.gui_runtime as r
from free_euler.gui_mesh import frames,tube_mesh,geometry_bounds,shaded_facecolors

def test_reference_geometry_and_b0_provenance():
    for i,c in [(0,1),(1,1),(2,1),(3,3),(4,3),(5,3)]:
        comps=r.load_preset(r.PRESETS[i]);assert len(comps)==c
        assert all(np.isfinite(x).all() and len(x)>7 for x in comps)
    assert len(r.load_preset(r.PRESETS[1])[0])==4096
    assert 'RUBAN_T2_3_B0_77over500_N4096_NOMINAL.xyz' in r.geometry_hashes(r.RunConfig())

def test_mesh_parallel_frame_is_orthonormal():
    x=r.load_preset(r.PRESETS[1])[0][::16]
    t,n,b=frames(x)
    for a in (t,n,b):assert np.allclose(np.linalg.norm(a,axis=1),1,atol=1e-5)
    assert np.max(np.abs(np.sum(t*n,axis=1)))<1e-5
    assert np.max(np.abs(np.sum(n*b,axis=1)))<1e-5

def test_closed_mesh_validates_indexing():
    verts,tris,col=tube_mesh(r.load_preset(r.PRESETS[3]),.05,64,8)
    assert verts.shape==(3*64*8,3)
    assert tris.shape==(3*64*8*2,3)
    assert tris.min()>=0 and tris.max()<len(verts)
    assert np.isfinite(verts).all() and np.isfinite(col).all()

def test_geometry_bounds():
    cen,span=geometry_bounds(r.load_preset(r.PRESETS[0]))
    assert span>1 and abs(cen[0])<1e-6

def test_core_sigma_independent_from_geometry():
    a=r.RunConfig(sigma=.3,grid=32)
    b=r.RunConfig(sigma=.4,grid=32)
    assert np.array_equal(r.load_preset(a.preset)[0],r.load_preset(b.preset)[0])

def test_box_guard_fail_closed():
    comps=r.load_preset(r.PRESETS[0])
    with pytest.raises(ValueError,match='CORE_UNDERRESOLVED'):
        r.grid_geometry_guard(comps,r.RunConfig(sigma=.1,grid=24))
    with pytest.raises(ValueError,match='BOUNDARY_INITIALIZATION_RISK'):
        r.grid_geometry_guard(comps,r.RunConfig(sigma=.5,box=5,grid=24))
    assert r.grid_geometry_guard(comps,r.RunConfig())['sigma_over_h']>1.5

def test_borromean_refuses_clipped_default_box():
    for p in (r.PRESETS[4],r.PRESETS[5]):
        with pytest.raises(ValueError,match='BOUNDARY_INITIALIZATION_RISK'):
            r.grid_geometry_guard(r.load_preset(p),r.RunConfig(preset=p))

def test_field_cloud_uses_real_omega_cells():
    w=np.zeros((3,8,8,8));w[0,4,4,4]=5;w[0,3,4,4]=2
    p,v=r.field_cloud(w,8.,.3,100)
    assert len(p)==2 and sorted(v)==pytest.approx([.4,1.])
    assert np.any(np.all(p==[.5,.5,.5],axis=1))

def test_config_guard():
    with pytest.raises(ValueError):r.RunConfig(grid=25).validate()
    with pytest.raises(ValueError):r.RunConfig(backend='fake').validate()
    with pytest.raises(ValueError):r.RunConfig(preset='Custom XYZ').validate()
    assert r.RunConfig().validate().backend=='numpy'

def test_optional_gui_imports_headless():
    import free_euler.gui
    import free_euler.gui_desktop
    import free_euler.gui_vulkan
    assert callable(free_euler.gui.main)

def test_gui_vulkan_cloud_colors_finite():
    from free_euler.gui_vulkan import _cloud_rgb
    c=_cloud_rgb([0,.5,1]);assert c.shape==(3,3)
    assert np.isfinite(c).all() and np.min(c)>=0 and np.max(c)<=1

def test_actual_cpu_worker_outputs_full_fields(tmp_path,monkeypatch):
    monkeypatch.setattr(r,'OUTPUTS',tmp_path)
    w=r.EulerWorker()
    cfg=r.RunConfig(preset=r.PRESETS[0],backend='numpy',grid=24,box=6.,sigma=.4,
                    dt_cap=.001,final_time=.001,max_steps=2,max_curve_samples=48)
    w.start(cfg);w.thread.join(timeout=90)
    assert not w.running(), 'CPU Euler worker did not finish in 90 seconds'
    events=[]
    while not w.events.empty():events.append(w.events.get_nowait())
    assert not [x for x in events if x[0]=='error'],events
    assert w.output_dir is not None
    led=json.loads((w.output_dir/'result_ledger.json').read_text())
    assert led['run_status']=='COMPLETED_EXPLORATORY'
    assert led['full_field_cpu_gpu_parity']=='NOT_EXECUTED'
    data=sorted(w.output_dir.glob('field_step_*.npz'))
    assert len(data)==2
    with np.load(data[-1]) as z:
        assert z['omega'].shape==(3,24,24,24)
        assert z['velocity'].shape==(3,24,24,24)
        assert z['omega'].dtype==np.float64
        assert np.isfinite(z['velocity']).all()


def test_shaded_preview_has_real_face_colors():
    v,i,c=tube_mesh(r.load_preset(r.PRESETS[0]),.04,32,8)
    fc=shaded_facecolors(v,i,c)
    assert fc.shape==(len(i),3)
    assert np.isfinite(fc).all() and 0<=fc.min()<fc.max()<=1


def test_extended_grid_limit_configuration_only():
    assert r.RunConfig(grid=128).validate().grid==128
    assert r.RunConfig(grid=256).validate().grid==256
    with pytest.raises(ValueError, match='256'):
        r.RunConfig(grid=258).validate()
