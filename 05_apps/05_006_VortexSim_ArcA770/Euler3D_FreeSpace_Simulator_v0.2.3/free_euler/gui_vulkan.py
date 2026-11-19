"""Legacy-inspired Taichi Vulkan 3D viewer for the *new* free-space Euler state.

Taichi is OPTIONAL and only renders. It does not execute the legacy filament
barrier or any non-Euler forces. Material-vortex topology is not inferred.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
from .gui_mesh import tube_mesh,geometry_bounds
from .gui_runtime import (ROOT,PRESETS,load_preset,RunConfig,EulerWorker,
                          field_cloud,geometry_meta,grid_geometry_guard)
from .gui_repair import (suggest_repairs,preferred_autofix,with_repair_provenance,diagnose)


def _cloud_rgb(weights):
    # Bright turquoise -> orange -> red, spectral vorticity *magnitude* only.
    w=np.asarray(weights,dtype=np.float32)
    return np.stack([np.clip(.10+1.15*w,0,1),np.clip(.68+.4*w-1.05*w*w,0,1),
                     np.clip(1.03-.93*w,0,1)],axis=1).astype(np.float32)


def main(xyz_files=()):
    import taichi as ti
    try:ti.init(arch=ti.vulkan,device_memory_GB=3.0,default_fp=ti.f32,fast_math=False)
    except Exception as exc:raise RuntimeError('Vulkan renderer unavailable; launch --renderer desktop instead') from exc
    MAXV=20000;MAXI=140000;MAXP=4500
    mesh_v=ti.Vector.field(3,ti.f32,shape=MAXV)
    mesh_norm=ti.Vector.field(3,ti.f32,shape=MAXV)
    mesh_col=ti.Vector.field(3,ti.f32,shape=MAXV)
    mesh_ix=ti.field(ti.i32,shape=MAXI)
    cloud_p=ti.Vector.field(3,ti.f32,shape=MAXP)
    cloud_c=ti.Vector.field(3,ti.f32,shape=MAXP)
    win=ti.ui.Window('Euler 3D Free-Space v0.2.3 | SST research | Vulkan',res=(1600,960),vsync=True)
    canvas=win.get_canvas();scene=ti.ui.Scene();cam=ti.ui.Camera()
    cam.position(2.7,-3.1,2.0);cam.lookat(0,0,0);cam.up(0,0,1)
    worker=EulerWorker();preset_idx=6 if xyz_files else 1
    preset=PRESETS[preset_idx];custom=tuple(str(p) for p in xyz_files)
    comps=load_preset(preset,custom)
    backend_idx=0;backends=['numpy','xpu','cuda'];grid=24;sigma=.4;box=6.;dt_cap=.003;final_time=.006
    tube_rad=.043;thresh=.22;color_mode=0;latest_w=None;latest_box=box
    index_count=0;cloud_count=0;show_tubes=True;show_cloud=False;run_status='PREVIEW ONLY';diag={}
    gmeta=geometry_meta(comps);current_title='GEOMETRY PREVIEW';error_text='';busy=False
    auto_repair=False;repair_suggestions=[];pending_original=None

    def remesh():
        nonlocal index_count
        verts,inds,cols=tube_mesh(comps,tube_rad,n_curve=192,n_circle=12)
        if len(verts)>MAXV or inds.size>MAXI:raise ValueError('GPU mesh display capacity exceeded')
        n=len(verts);index_count=inds.size
        mesh_v.from_numpy(np.pad(verts,((0,MAXV-n),(0,0))))
        mesh_col.from_numpy(np.pad(cols,((0,MAXV-n),(0,0))))
        # Vertex radial normals from displaced centerline points (visual only).
        mesh_norm.from_numpy(np.pad(np.zeros_like(verts),((0,MAXV-n),(0,0))))
        mesh_ix.from_numpy(np.pad(inds.ravel(),(0,MAXI-inds.size)))

    def recalc_cloud():
        nonlocal cloud_count
        if latest_w is None:cloud_count=0;return
        pos,mag=field_cloud(latest_w,latest_box,threshold=thresh,max_points=MAXP)
        cloud_count=len(pos)
        if cloud_count:
            cloud_p.from_numpy(np.pad(pos,((0,MAXP-cloud_count),(0,0))))
            cloud_c.from_numpy(np.pad(_cloud_rgb(mag),((0,MAXP-cloud_count),(0,0))))

    def choose_preset(pidx):
        nonlocal comps,gmeta,preset,preset_idx,latest_w,show_cloud,run_status,error_text,repair_suggestions,pending_original
        if worker.running():return
        try:
            preset_idx=pidx;preset=PRESETS[pidx];comps=load_preset(preset,custom)
            gmeta=geometry_meta(comps)
            remesh();latest_w=None;show_cloud=False;run_status='REFERENCE ONLY';error_text='';repair_suggestions=[];pending_original=None
            center,span=geometry_bounds(comps)
            cam.position(float(center[0]+span*.9),float(center[1]-span*1.7),float(center[2]+span*.8))
            cam.lookat(float(center[0]),float(center[1]),float(center[2]))
        except Exception as e:error_text=str(e)

    remesh()
    center0,span0=geometry_bounds(comps)
    cam.position(float(center0[0]+span0*.9),float(center0[1]-span0*1.7),float(center0[2]+span0*.8))
    cam.lookat(float(center0[0]),float(center0[1]),float(center0[2]))
    while win.running:
        cam.track_user_inputs(win,movement_speed=.05,hold_key=ti.ui.RMB)
        # Reset camera center when a new large geometry is imported by changing its preset.
        scene.set_camera(cam);scene.ambient_light((.35,.38,.44))
        scene.point_light(pos=(3.,-3.,4.),color=(1.,.92,.83))
        scene.point_light(pos=(-3.,2.,-1.),color=(.35,.7,1.))
        canvas.set_background_color((.027,.038,.060))
        if show_tubes and index_count:
            scene.mesh(mesh_v,indices=mesh_ix,per_vertex_color=mesh_col,index_count=index_count,two_sided=True)
        if show_cloud and cloud_count:
            scene.particles(cloud_p,radius=max(box/grid*.20,.02),per_vertex_color=cloud_c,index_count=cloud_count)
        canvas.scene(scene)
        for _ in range(3):
            try:kind,data=worker.events.get_nowait()
            except __import__('queue').Empty:break
            if kind=='status':run_status=data
            elif kind=='snapshot':
                diag=data['diag'];latest_w=data['omega'];latest_box=data['box'];show_cloud=True
                recalc_cloud();run_status=f"STEP {diag['step']} / t={diag['time']:.5g}"
            elif kind=='completed':run_status=data['ledger']['run_status']+' (UNCERTIFIED)'
            elif kind=='error':
                error_text=data['message'];run_status='ERROR (SEE LOG)'
                if any(k in error_text for k in ('CORE_UNDERRESOLVED','BOUNDARY_INITIALIZATION_RISK')):
                    try:
                        pending_original=RunConfig(preset=preset,custom_files=custom,backend=backends[backend_idx],
                            grid=grid,box=box,sigma=sigma,dt_cap=dt_cap,final_time=final_time)
                        repair_suggestions=[o for o in suggest_repairs(pending_original,comps)
                                            if 4.0 <= o.config.box <= 30.0
                                            and .05 <= o.config.sigma <= 1.0]
                    except ValueError:repair_suggestions=[]
        gui=win.get_gui()
        with gui.sub_window('GEOMETRY / EULER (EXPERIMENTAL)',.01,.02,.31,.82):
            gui.text('SST | Euler 3D Free-Space Simulator v0.2.3')
            gui.text('Vulkan 3D viewer • NOT physical certification')
            gui.text('Selected: '+preset[:38])
            if gui.button('Ring / unknot'):choose_preset(0)
            if gui.button('Ruban T(2,3) B0=77/500'):choose_preset(1)
            if gui.button('Ruban T(2,3) old B0=0.2'):choose_preset(2)
            if gui.button('Ruban T(3,6) three components'):choose_preset(3)
            if gui.button('Borromean flat'):choose_preset(4)
            if gui.button('Borromean balanced'):choose_preset(5)
            if custom and gui.button('Custom XYZ'):choose_preset(6)
            gui.text('---- Independent physics controls ----')
            new_grid=gui.slider_int('Grid N (even)',grid,16,256)
            grid=2*round(new_grid/2)
            sigma=gui.slider_float('Gaussian core sigma',sigma,.05,1.0)
            box=gui.slider_float('Finite box length',box,4.0,30.0)
            dt_cap=gui.slider_float('Maximum dt',dt_cap,.0002,.02)
            final_time=gui.slider_float('Final time',final_time,.001,.05)
            tube_prev=tube_rad
            tube_rad=gui.slider_float('Display radius only',tube_rad,.008,.15)
            if abs(tube_rad-tube_prev)>1e-5:
                if not worker.running():remesh()
            if gui.button('Backend: '+backends[backend_idx]):backend_idx=(backend_idx+1)%3
            show_tubes=gui.checkbox('Reference tube (NOT transported)',show_tubes)
            show_cloud=gui.checkbox('Measured vorticity grid cloud',show_cloud)
            new_thresh=gui.slider_float('Cloud cutoff',thresh,.07,.9)
            if abs(new_thresh-thresh)>1e-3:thresh=new_thresh;recalc_cloud()
            auto_repair=gui.checkbox('Auto-fix N only (opt-in, <=4x grid RAM)',auto_repair)
            if gui.button('START Euler / actual solver') and not worker.running():
                try:
                    requested=RunConfig(preset=preset,custom_files=custom,backend=backends[backend_idx],
                                          grid=grid,box=box,sigma=sigma,dt_cap=dt_cap,
                                          final_time=final_time).validate()
                    repair_suggestions=[];pending_original=None
                    try:grid_geometry_guard(comps,requested)
                    except ValueError as err:
                        if not any(k in str(err) for k in ('CORE_UNDERRESOLVED','BOUNDARY_INITIALIZATION_RISK')):raise
                        repair_suggestions=[o for o in suggest_repairs(requested,comps)
                                            if 4.0 <= o.config.box <= 30.0
                                            and .05 <= o.config.sigma <= 1.0]
                        pending_original=requested;error_text=str(err)
                        auto=preferred_autofix(repair_suggestions) if auto_repair else None
                        if auto is not None:
                            requested=with_repair_provenance(requested,auto,'OPT_IN_AUTO_N_ONLY')
                            grid=requested.grid;box=requested.box;sigma=requested.sigma
                            repair_suggestions=[];pending_original=None
                        else:
                            run_status='INPUT REPAIR NEEDED'
                            requested=None
                    if requested is not None:
                        worker.start(requested);run_status='INITIALIZING';error_text=''
                except Exception as e:error_text=str(e)
            if gui.button('PAUSE / RESUME') and worker.running():worker.toggle_pause()
            if gui.button('STOP') and worker.running():worker.request_stop()
        with gui.sub_window('DIAGNOSTICS / RESEARCH GATES',.70,.02,.29,.70):
            gui.text('RUN: '+run_status[:45])
            gui.text(f"Geometry components: {gmeta['component_count']}")
            gui.text(f"Reference length: {gmeta['length']:.6g}")
            gui.text(f"Geometric bend B*: {gmeta['bending_star']:.6g}")
            gui.text('B* is NOT volumetric enstrophy')
            gui.text(f'Grid N={grid}, sigma={sigma:.4f}')
            if diag:
                for key in ('step','time','energy_omega_dot_A','energy_u2_inside_box',
                            'helicity_inside_box','enstrophy_inside_box','div_u_max',
                            'div_omega_max','boundary_omega_frac'):
                    v=diag.get(key)
                    if v is not None:gui.text(f'{key[:24]}: {float(v):.4g}')
            else:gui.text('Euler vorticity: NOT_EXECUTED')
            gui.text('Geometry display != Euler material tube')
            gui.text('Framework CERTIFY: NOT_EXECUTED')
            gui.text('Convergence: UNRESOLVED')
            if error_text:gui.text(('ERROR: '+error_text)[:110])
            if repair_suggestions and pending_original is not None and not worker.running():
                gui.text('Verified correction + run:')
                for suggestion in repair_suggestions[:4]:
                    if gui.button(suggestion.label[:70]):
                        try:
                            corrected=with_repair_provenance(pending_original,suggestion,'MANUAL_SUGGESTION')
                            grid=corrected.grid;box=corrected.box;sigma=corrected.sigma
                            worker.start(corrected)
                            run_status='INITIALIZING WITH EXPLICIT REPAIR'
                            error_text='';repair_suggestions=[];pending_original=None
                        except Exception as e:error_text=str(e)
            gui.text('Sigma and box changes modify the experiment.')
        win.show()
    worker.request_stop()
