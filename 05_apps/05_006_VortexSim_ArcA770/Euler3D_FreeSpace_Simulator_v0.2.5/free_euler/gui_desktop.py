"""Tkinter GUI inspired by the original 05_006 viewer; actual Euler solver is separate."""
from __future__ import annotations
import os
import sys
from pathlib import Path
import json
import queue
import subprocess
import threading
from dataclasses import replace
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import numpy as np
from .gui_runtime import (RunConfig,PRESETS,ROOT,EulerWorker,load_preset,
                          geometry_meta,geometry_hashes,field_cloud,grid_geometry_guard)
from .gui_repair import (diagnose,suggest_repairs,preferred_autofix,
                         with_repair_provenance)
from .gui_mesh import tube_mesh,geometry_bounds,PALETTE,shaded_facecolors
from .gui_run_presets import RUN_PROFILES, profile_candidate, format_profile_fields

BG='#0c1322';PANEL='#17243a';TEXT='#dbe7fa';MUTED='#91a9cb';ACCENT='#21c9e8'

class EulerDesktop:
    def __init__(self,root):
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg,NavigationToolbar2Tk
        from mpl_toolkits.mplot3d.art3d import Poly3DCollection
        self.Poly3DCollection=Poly3DCollection
        self.root=root;root.title('Euler 3D Free-Space Simulator v0.2.5 | Research GUI')
        root.geometry('1600x960');root.minsize(1180,720);root.configure(bg=BG)
        self.worker=EulerWorker();self.proc_events=queue.Queue();self.last_w=None;self.last_box=6.;self.components=None
        self.last_diagnostics={};self.custom_files=();self.log_lines=[]
        self.preset=tk.StringVar(value=PRESETS[1]);self.backend=tk.StringVar(value='numpy')
        self.grid=tk.StringVar(value='24');self.box=tk.StringVar(value='6.0')
        self.sigma=tk.StringVar(value='0.40');self.gamma=tk.StringVar(value='1.0')
        self.density=tk.StringVar(value='1.0');self.dt=tk.StringVar(value='0.003')
        self.tend=tk.StringVar(value='0.006');self.visual_radius=tk.DoubleVar(value=.043)
        self.view=tk.StringVar(value='Geometry');self.cloud_threshold=tk.DoubleVar(value=.22)
        self.status=tk.StringVar(value='READY — geometry preview only · physics not certified')
        self.auto_fix=tk.BooleanVar(value=False)
        self.run_profile=tk.StringVar(value='Manual / unchanged')
        self._applying_profile=False
        self.repair_window=None
        self._style()
        main=tk.Frame(root,bg=BG);main.pack(fill='both',expand=True)
        left_shell=tk.Frame(main,width=306,bg=PANEL)
        left_shell.pack(side='left',fill='y')
        left_shell.pack_propagate(False)
        sidebar_canvas=tk.Canvas(left_shell,bg=PANEL,highlightthickness=0,borderwidth=0)
        sidebar_scroll=ttk.Scrollbar(left_shell,orient='vertical',command=sidebar_canvas.yview)
        sidebar_canvas.configure(yscrollcommand=sidebar_scroll.set)
        sidebar_scroll.pack(side='right',fill='y')
        sidebar_canvas.pack(side='left',fill='both',expand=True)
        self.left=tk.Frame(sidebar_canvas,bg=PANEL,padx=12,pady=12)
        sidebar_window=sidebar_canvas.create_window((0,0),window=self.left,anchor='nw')
        self.left.bind('<Configure>',lambda e:sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox('all')))
        sidebar_canvas.bind('<Configure>',lambda e:sidebar_canvas.itemconfigure(sidebar_window,width=e.width))
        def _wheel(e):
            sidebar_canvas.yview_scroll(-int(e.delta/120) if e.delta else 0,'units')
        for widget in (self.left,sidebar_canvas):
            widget.bind('<MouseWheel>',_wheel)
        self.sidebar_canvas=sidebar_canvas
        right=tk.Frame(main,width=314,bg=PANEL,padx=12,pady=12);right.pack(side='right',fill='y');right.pack_propagate(False)
        center=tk.Frame(main,bg=BG);center.pack(side='left',fill='both',expand=True)
        head=tk.Frame(center,bg=BG);head.pack(fill='x',padx=15,pady=(8,0))
        tk.Label(head,text='EULER 3D  /  FREE-SPACE',font=('Segoe UI',17,'bold'),fg=TEXT,bg=BG).pack(side='left')
        tk.Label(head,text='v0.2.5  •  DEVELOPMENT',font=('Segoe UI',9,'bold'),fg='#ffbd69',bg=BG).pack(side='right')
        self.fig=Figure(figsize=(9,7),dpi=96,facecolor=BG)
        self.ax=self.fig.add_subplot(111,projection='3d',proj_type='persp')
        self._plot_style()
        self.canvas=FigureCanvasTkAgg(self.fig,master=center)
        self.canvas.get_tk_widget().pack(fill='both',expand=True,padx=4,pady=4)
        toolbar=NavigationToolbar2Tk(self.canvas,center,pack_toolbar=False)
        toolbar.configure(background=BG)
        toolbar.pack(fill='x')
        self.fig.canvas.mpl_connect('button_release_event',self._remember_camera)
        self.camera_angles=(22,-57)
        tk.Label(center,textvariable=self.status,anchor='w',fg='#8fb5cd',bg=BG,font=('Consolas',9)).pack(fill='x',padx=15,pady=(0,8))
        self._controls()
        for var in (self.grid,self.box,self.sigma,self.gamma,self.density,self.dt,self.tend):
            var.trace_add('write',lambda *_:self._profile_manual_change())
        self._telemetry(right)
        self.preview()
        root.after(160,self._poll)
        root.protocol('WM_DELETE_WINDOW',self.close)


    def _style(self):
        s=ttk.Style(self.root)
        s.theme_use('clam')
        # Windows 'readonly' comboboxes otherwise map white text onto a pale field.
        s.configure('TFrame',background=PANEL)
        s.configure('TLabel',background=PANEL,foreground=TEXT,font=('Segoe UI',10))
        s.configure('TButton',font=('Segoe UI',10),background='#274560',foreground=TEXT,padding=7,borderwidth=0)
        s.map('TButton',background=[('active','#32678a')])
        s.configure('Euler.TCombobox',fieldbackground='#132942',background='#31516f',foreground='#f4f8ff',
                    arrowcolor='#f4f8ff',selectbackground='#132942',selectforeground='#f4f8ff',padding=5)
        s.map('Euler.TCombobox',fieldbackground=[('readonly','#132942'),('disabled','#26354b')],
              foreground=[('readonly','#f4f8ff'),('disabled','#aab8c9')],
              selectforeground=[('readonly','#f4f8ff')],selectbackground=[('readonly','#132942')],
              arrowcolor=[('readonly','#f4f8ff')])
        s.configure('Euler.TSpinbox',fieldbackground='#101c2e',background='#31516f',foreground='#f4f8ff',
                    insertcolor='#f4f8ff',arrowcolor='#f4f8ff',padding=3,bordercolor='#50708b',
                    lightcolor='#50708b',darkcolor='#50708b',arrowsize=13)
        s.map('Euler.TSpinbox',fieldbackground=[('!disabled','#101c2e')],
              foreground=[('!disabled','#f4f8ff')],arrowcolor=[('active','#31d4fa'),('!disabled','#f4f8ff')])
        s.configure('TEntry',fieldbackground=BG,foreground=TEXT,insertcolor=TEXT,padding=5)
        s.configure('Horizontal.TScale',background=PANEL)
        self.root.option_add('*TCombobox*Listbox.background','#132942')
        self.root.option_add('*TCombobox*Listbox.foreground','#f4f8ff')
        self.root.option_add('*TCombobox*Listbox.selectBackground','#32678a')
        self.root.option_add('*TCombobox*Listbox.selectForeground','#ffffff')

    def _label(self,text):
        ttk.Label(self.left,text=text).pack(anchor='w',pady=(6,2))

    def _field(self,caption,var):
        spec={
          'Grid N':(16,256,16,'%.0f','+16'),
          'Domain box':(.5,128,.5,'%.2f','±0.5'),
          'Core sigma':(.005,10,.025,'%.4f','±.025'),
          'Circulation':(.01,1000,.1,'%.3f','±0.1'),
          'Density':(1e-6,10000,.1,'%.3f','±0.1'),
          'dt cap':(1e-6,1,.0001,'%.5f','±.0001'),
          'Final time':(1e-6,100,.002,'%.4f','±.002'),
        }
        mn,mx,step,fmt,hint=spec[caption]
        frame=tk.Frame(self.left,bg=PANEL)
        frame.pack(fill='x',pady=2)
        tk.Label(frame,text=caption,fg=MUTED,bg=PANEL,width=13,anchor='w',font=('Segoe UI',9)).pack(side='left')
        spin=ttk.Spinbox(frame,textvariable=var,from_=mn,to=mx,increment=step,format=fmt,
                         width=10,justify='right',style='Euler.TSpinbox')
        spin.pack(side='left',padx=(6,4))
        tk.Label(frame,text=hint,bg=PANEL,fg='#8ba7c5',font=('Segoe UI',8)).pack(side='left')
        return spin

    def _button(self,text,action,parent=None):
        b=ttk.Button(parent or self.left,text=text,command=action);b.pack(fill='x',pady=3);return b

    def _controls(self):
        tk.Label(self.left,text='GEOMETRY & PHYSICS',bg=PANEL,fg=TEXT,font=('Segoe UI',13,'bold')).pack(anchor='w')
        self._label('Knot / link')
        ttk.Combobox(self.left,textvariable=self.preset,values=PRESETS,state='readonly',style='Euler.TCombobox').pack(fill='x')
        self._button('Preview geometry',self.preview)
        self._button('Import custom XYZ component(s)',self.pick_xyz)
        self._label('Field backend')
        ttk.Combobox(self.left,textvariable=self.backend,values=('numpy','xpu','cuda'),state='readonly',style='Euler.TCombobox').pack(fill='x')
        self._label('Run preset · Apply to use')
        quick=tk.Frame(self.left,bg=PANEL);quick.pack(fill='x',pady=(0,3))
        ttk.Combobox(quick,textvariable=self.run_profile,values=tuple(RUN_PROFILES),state='readonly',
                     style='Euler.TCombobox',width=18).pack(side='left',fill='x',expand=True)
        ttk.Button(quick,text='Apply',width=7,command=self.apply_run_profile).pack(side='right',padx=(5,0))
        for caption,var in [('Grid N',self.grid),('Domain box',self.box),('Core sigma',self.sigma),
                             ('Circulation',self.gamma),('Density',self.density),
                             ('dt cap',self.dt),('Final time',self.tend)]:self._field(caption,var)
        ttk.Separator(self.left,orient='horizontal').pack(fill='x',pady=10)
        tk.Label(self.left,text='RENDER',bg=PANEL,fg=TEXT,font=('Segoe UI',11,'bold')).pack(anchor='w')
        ttk.Combobox(self.left,textvariable=self.view,values=('Geometry','Vorticity cloud','Overlay'),state='readonly',style='Euler.TCombobox').pack(fill='x',pady=3)
        self.view.trace_add('write',lambda *_:self.draw())
        ttk.Label(self.left,text='Visible tube radius (display only)').pack(anchor='w',pady=(5,0))
        ttk.Scale(self.left,from_=.008,to=.15,variable=self.visual_radius,command=lambda *_:self.draw_if_geometry()).pack(fill='x')
        ttk.Label(self.left,text='Vorticity threshold / max').pack(anchor='w',pady=(5,0))
        ttk.Scale(self.left,from_=.07,to=.90,variable=self.cloud_threshold,command=lambda *_:self.draw_if_cloud()).pack(fill='x')
        ttk.Separator(self.left,orient='horizontal').pack(fill='x',pady=10)
        self.auto_fix_box=ttk.Checkbutton(self.left,text='Auto-fix N only (≤4× grid RAM)',variable=self.auto_fix)
        self.auto_fix_box.pack(fill='x',pady=(2,4))
        self._button('▶  Start Euler simulation',self.start)
        self._button('⏯  Pause / Resume',self.pause)
        self._button('■  Stop',self.stop)
        self._button('Load saved vorticity NPZ',self.load_snapshot)
        self._button('Save current 3D view PNG',self.save_image)
        self._button('Open last output folder',self.open_output)
        self._button('ARCHIVE + all-runs report.pdf',self.archive_report)
        self._button('Four-term energy (Ruban + ring)',self.run_coupling)

    def _telemetry(self,right):
        tk.Label(right,text='DIAGNOSTICS',bg=PANEL,fg=TEXT,font=('Segoe UI',13,'bold')).pack(anchor='w')
        self.metric=tk.Text(right,height=23,bg='#0e1a2a',fg='#bbd4e8',insertbackground=TEXT,
                            font=('Consolas',9),wrap='none',borderwidth=0,padx=9,pady=12)
        self.metric.pack(fill='x',pady=(8,8));self.metric.configure(state='disabled')
        tk.Label(right,text='VALIDATION GATES',bg=PANEL,fg='#e3bb7e',font=('Segoe UI',11,'bold')).pack(anchor='w')
        tk.Label(right,text='P1C: use official provider CLI\nAS02–AS06: not certified\nField topology: not inferred\nGeometry tube: reference ONLY',
                 bg=PANEL,fg=MUTED,justify='left',font=('Consolas',9)).pack(anchor='w',pady=(5,8))
        self._button('Run installed provider preflight',self.provider_preflight,right)
        self._button('Import CPU + Intel Arc evidence',self.provider_import,right)
        tk.Label(right,text='LOG / ERRORS',bg=PANEL,fg=TEXT,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(10,2))
        self.logs=tk.Text(right,height=10,bg='#0e1a2a',fg='#9eb9d3',font=('Consolas',8),wrap='word',borderwidth=0)
        self.logs.pack(fill='both',expand=True)
        self._set_metrics({'geometry':'not yet loaded','backend':'NOT_EXECUTED','scientific':'UNRESOLVED'})

    def _log(self,text):
        self.logs.insert('end',text+'\n');self.logs.see('end')
    def _set_metrics(self,d):
        fmt=[]
        for k,v in d.items():
            if isinstance(v,float):v=f'{v:.6g}'
            fmt.append(f'{k}:\n  {v}')
        self.metric.configure(state='normal');self.metric.delete('1.0','end');self.metric.insert('end','\n'.join(fmt));self.metric.configure(state='disabled')

    def _plot_style(self):
        a=self.ax;a.set_facecolor(BG)
        a.xaxis.pane.fill=False;a.yaxis.pane.fill=False;a.zaxis.pane.fill=False
        a.xaxis.line.set_color('#50657d');a.yaxis.line.set_color('#50657d');a.zaxis.line.set_color('#50657d')
        a.tick_params(colors=MUTED,labelsize=7)
        a.set_xlabel('x',color=MUTED);a.set_ylabel('y',color=MUTED);a.set_zlabel('z',color=MUTED)
        a.grid(False)

    def _remember_camera(self,event):
        self.camera_angles=(self.ax.elev,self.ax.azim)

    def pick_xyz(self):
        p=filedialog.askopenfilenames(parent=self.root,title='Select one XYZ per closed component',filetypes=[('XYZ knots','*.xyz'),('All files','*.*')])
        if p:self.custom_files=tuple(p);self.preset.set(PRESETS[-1]);self.preview()

    def preview(self):
        try:
            self.components=load_preset(self.preset.get(),self.custom_files)
            self.last_w=None
            self._set_metrics({**geometry_meta(self.components),'view':'REFERENCE GEOMETRY ONLY',
                               'vorticity':'NOT_COMPUTED','Euler':'NOT_EXECUTED'})
            self.view.set('Geometry')
            self.status.set('GEOMETRY PREVIEW · centerline reference, NOT transported material vortex tube')
            self.draw()
        except Exception as e:messagebox.showerror('Geometry loading error',str(e),parent=self.root)


    def _profile_manual_change(self):
        if not self._applying_profile:
            self.run_profile.set('Manual / unchanged')

    def apply_run_profile(self):
        """Explicit action; verify against selected geometry before committing UI values."""
        name=self.run_profile.get()
        if name=='Manual / unchanged':
            return
        if self.worker.running():
            messagebox.showwarning('Busy','Stop the active run before applying a preset.',parent=self.root)
            return
        try:
            candidate=profile_candidate(self._safe_config(),name)
            grid_geometry_guard(load_preset(candidate.preset,candidate.custom_files),candidate)
        except Exception as exc:
            messagebox.showwarning('Preset refused',f'Not valid with current geometry: {exc}',parent=self.root)
            return
        values=format_profile_fields(candidate)
        self._applying_profile=True
        try:
            for attr,value in values.items():
                getattr(self,attr).set(value)
        finally:
            self._applying_profile=False
        self._log(f'EXPLICIT RUN PRESET {name}: N={candidate.grid} L={candidate.box} sigma={candidate.sigma} '
                  f'dt={candidate.dt_cap} t_final={candidate.final_time} (backend unchanged)')

    def _safe_config(self):
        return RunConfig(preset=self.preset.get(),backend=self.backend.get(),grid=int(self.grid.get()),
                         box=float(self.box.get()),sigma=float(self.sigma.get()),
                         circulation=float(self.gamma.get()),density=float(self.density.get()),
                         dt_cap=float(self.dt.get()),final_time=float(self.tend.get()),
                         custom_files=self.custom_files).validate()

    def _launch(self,cfg):
        if cfg.grid>128:
            factor=(cfg.grid/96.)**3
            if not messagebox.askyesno('Large 3D grid - memory / output warning',
                    f'N={cfg.grid} has {factor:.1f}x as many grid cells as N=96.\n'
                    'FFT convolution, temporary solver arrays, and full field snapshots '
                    'can require substantially more VRAM/RAM and disk.\n\n'
                    'Proceed with explicit high-resolution experiment?',parent=self.root):
                self._log('High-resolution run cancelled before memory allocation')
                return
        self.worker.start(cfg)
        self.status.set(f'INITIALIZING {cfg.backend.upper()} · experimental Euler, not certified')
        self._log(f'Started: {cfg.preset} N={cfg.grid} box={cfg.box} sigma={cfg.sigma} backend={cfg.backend}')
        if cfg.repair_record:
            self._log('INPUT REPAIR: '+json.dumps(cfg.repair_record['field_changes'],sort_keys=True))

    def _apply_repair(self,original,proposal,mode):
        if self.worker.running():
            messagebox.showwarning('Euler busy','Stop the current run before applying a correction.',parent=self.root)
            return
        candidate=with_repair_provenance(original,proposal,mode)
        self.grid.set(str(candidate.grid));self.box.set(f'{candidate.box:.9g}');self.sigma.set(f'{candidate.sigma:.9g}')
        if self.repair_window is not None:
            try:self.repair_window.destroy()
            except tk.TclError:pass
            self.repair_window=None
        try:
            # Validate the displayed values as well as the full-precision candidate.
            display_cfg=self._safe_config()
            grid_geometry_guard(load_preset(display_cfg.preset,display_cfg.custom_files),display_cfg)
            self._launch(candidate)
        except Exception as e:
            messagebox.showerror('Adjusted run rejected',str(e),parent=self.root)

    def _repair_dialog(self,cfg,components,reason):
        options=suggest_repairs(cfg,components)
        d=diagnose(components,cfg)
        if self.repair_window is not None:
            try:self.repair_window.destroy()
            except tk.TclError:pass
        win=tk.Toplevel(self.root);self.repair_window=win
        win.title('Euler input guard — verified suggestions')
        pop_h=265+min(len(options),5)*76
        self.root.update_idletasks()
        pop_x=self.root.winfo_rootx()+max(15,(self.root.winfo_width()-760)//2)
        pop_y=self.root.winfo_rooty()+max(15,(self.root.winfo_height()-pop_h)//2)
        win.geometry(f'760x{pop_h}+{pop_x}+{pop_y}')
        win.minsize(660,320);win.configure(bg=PANEL);win.transient(self.root)
        win.protocol('WM_DELETE_WINDOW',lambda:(win.destroy(),setattr(self,'repair_window',None)))
        tk.Label(win,text='Simulation blocked: numerical initialization is under-resolved',
                 bg=PANEL,fg='#ffcf83',font=('Segoe UI',12,'bold'),wraplength=720).pack(anchor='w',padx=16,pady=(13,8))
        tk.Label(win,text=str(reason),bg=PANEL,fg=TEXT,wraplength=710,justify='left').pack(anchor='w',padx=16,pady=(0,8))
        info=(f'N={cfg.grid}  |  box={cfg.box:.6g}  |  sigma={cfg.sigma:.6g}  |  '
              f'sigma/h={d["sigma_over_h"]:.4g} (min {d["required_sigma_over_h"]})  |  '
              f'margin/sigma={d["margin"]/cfg.sigma:.3g} (min 4)')
        tk.Label(win,text=info,bg=PANEL,fg=ACCENT,font=('Consolas',9),wraplength=710).pack(anchor='w',padx=16,pady=(0,6))
        tk.Label(win,text='Choose an explicit correction and run. Only suggestions satisfying BOTH guards are shown.',
                 bg=PANEL,fg=MUTED,wraplength=710,justify='left').pack(anchor='w',padx=16,pady=(0,9))
        if not options:
            tk.Label(win,text='No safe correction within N≤256. Change geometry/scale or use a separately validated high-resolution solver.',
                     bg=PANEL,fg='#ffbd69',wraplength=710).pack(anchor='w',padx=16,pady=12)
        for option in options[:5]:
            block=tk.Frame(win,bg='#142136');block.pack(fill='x',padx=14,pady=3)
            title=f'▶ {option.label}    (σ/h={option.sigma_over_h:.3f}; margin/σ={option.margin_over_sigma:.2f})'
            ttk.Button(block,text=title,command=lambda choice=option:self._apply_repair(cfg,choice,'MANUAL_SUGGESTION')).pack(fill='x')
            note=option.details+f' Estimated N³ memory multiplier: {option.grid_memory_factor:.2f}×.'
            tk.Label(block,text=note,bg='#142136',fg=MUTED,wraplength=700,justify='left',font=('Segoe UI',8)).pack(anchor='w',padx=7,pady=(0,3))
        tk.Label(win,text='IMPORTANT: sigma changes the regularization; box changes the domain. Every selected change is saved in provenance.',
                 bg=PANEL,fg='#ffcf83',wraplength=710,justify='left').pack(anchor='w',padx=16,pady=12)
        ttk.Button(win,text='Cancel — keep original parameters',command=win.destroy).pack(anchor='e',padx=16,pady=(0,12))
        win.grab_set()

    def start(self):
        try:
            if self.worker.running():raise ValueError('A run is already active. Pause or stop it first.')
            cfg=self._safe_config()
            comps=load_preset(cfg.preset,cfg.custom_files)
            try:
                grid_geometry_guard(comps,cfg)
            except ValueError as e:
                if not any(tag in str(e) for tag in ('CORE_UNDERRESOLVED','BOUNDARY_INITIALIZATION_RISK')):
                    raise
                suggestions=suggest_repairs(cfg,comps)
                auto=preferred_autofix(suggestions) if self.auto_fix.get() else None
                if auto is not None:
                    self._log('OPT-IN AUTO-REPAIR: N-only correction, sigma and box unchanged')
                    self._apply_repair(cfg,auto,'OPT_IN_AUTO_N_ONLY')
                else:
                    self._repair_dialog(cfg,comps,e)
                return
            self._launch(cfg)
        except Exception as e:
            messagebox.showerror('Run refused',str(e),parent=self.root)

    def pause(self):
        if self.worker.running():
            self.worker.toggle_pause();self._log('PAUSED' if self.worker.pause.is_set() else 'RESUMED')
    def stop(self):
        if self.worker.running():self.worker.request_stop();self._log('STOP REQUESTED')
    def draw_if_geometry(self):
        if self.view.get()!='Vorticity cloud':self.draw()
    def draw_if_cloud(self):
        if self.view.get()!='Geometry':self.draw()

    def draw(self):
        if self.components is None:return
        az=self.ax.azim;el=self.ax.elev
        # Preserve user-interactive camera when rerendering.
        self.ax.cla();self._plot_style()
        mode=self.view.get();cloud_n=0
        bounds_comps=list(self.components)
        if mode in ('Geometry','Overlay'):
            verts,tri,colors=tube_mesh(self.components,radius=self.visual_radius.get(),n_curve=160,n_circle=10)
            faces=verts[tri]
            facecolors=shaded_facecolors(verts,tri,colors)
            m=self.Poly3DCollection(faces,facecolors=facecolors,edgecolor='none',alpha=.93,zsort='average')
            self.ax.add_collection3d(m)
        if mode in ('Vorticity cloud','Overlay') and self.last_w is not None:
            pos,amp=field_cloud(self.last_w,self.last_box,threshold=self.cloud_threshold.get(),max_points=3000)
            cloud_n=len(pos)
            if cloud_n:
                import matplotlib.cm as cm
                col=cm.get_cmap('turbo')(amp)
                self.ax.scatter(pos[:,0],pos[:,1],pos[:,2],s=5+17*amp,c=col,depthshade=False,alpha=.60)
                bounds_comps=[*bounds_comps,pos]
        elif mode=='Vorticity cloud':
            self.ax.text2D(.27,.48,'No Euler field loaded yet',transform=self.ax.transAxes,color='#efa873')
        cen,rad=geometry_bounds(bounds_comps)
        self.ax.set(xlim=(cen[0]-rad,cen[0]+rad),ylim=(cen[1]-rad,cen[1]+rad),zlim=(cen[2]-rad,cen[2]+rad))
        self.ax.set_box_aspect((1,1,1),zoom=.90)
        self.ax.view_init(elev=el,azim=az)
        self.ax.set_title('REFERENCE TUBES' if mode=='Geometry' else f'VORTICITY GRID SAMPLES  |  {cloud_n} points',color=TEXT,fontsize=11,pad=16)
        self.canvas.draw_idle()

    def _poll(self):
        try:
            while True:
                code,txt=self.proc_events.get_nowait()
                self._finish_external(code,txt)
        except queue.Empty:pass
        for _ in range(4):
            try:kind,data=self.worker.events.get_nowait()
            except queue.Empty:break
            if kind=='status':self.status.set(data);self._log(data)
            elif kind=='snapshot':
                self.last_w=data['omega'];self.last_box=data['box'];self.last_diagnostics=data['diag']
                d=data['diag']
                self.status.set(f"EULER {d['backend']} · step={d['step']} t={d['time']:.6f} · NOT CERTIFIED")
                self._set_metrics({k:d[k] for k in ['backend','step','time','energy_omega_dot_A',
                     'energy_u2_inside_box','helicity_inside_box','enstrophy_inside_box',
                     'div_u_max','div_omega_max','omega_max','boundary_omega_frac',
                     'initial_solenoidal_reconstruction_change'] if k in d})
                if self.view.get()=='Geometry':self.view.set('Vorticity cloud')
                else:self.draw()
            elif kind=='completed':
                self._log(f"FINISHED {data['ledger']['run_status']} · {data['output']}")
                self.status.set(f"{data['ledger']['run_status']} · UNRESOLVED physics · {data['output']}")
            elif kind=='error':
                self.status.set('ERROR · NO CERTIFICATION');self._log(data['traceback'])
                error=data['message']
                if any(tag in error for tag in ('CORE_UNDERRESOLVED','BOUNDARY_INITIALIZATION_RISK')):
                    try:
                        cfg=self._safe_config()
                        comps=load_preset(cfg.preset,cfg.custom_files)
                        self.root.after(100,lambda c=cfg,pts=comps,msg=error:self._repair_dialog(c,pts,msg))
                    except Exception:messagebox.showerror('Euler run failed',error,parent=self.root)
                else:
                    messagebox.showerror('Euler run failed',error,parent=self.root)
        self.root.after(160,self._poll)

    def save_image(self):
        p=filedialog.asksaveasfilename(parent=self.root,defaultextension='.png',filetypes=[('PNG','*.png')])
        if p:self.fig.savefig(p,dpi=150,facecolor=BG);self._log('Saved view: '+p)

    def load_snapshot(self):
        p=filedialog.askopenfilename(parent=self.root,filetypes=[('NumPy saved field','*.npz')])
        if not p:return
        try:
            with np.load(p) as z:
                key='omega' if 'omega' in z else 'omega_final'
                self.last_w=np.asarray(z[key]);self.last_box=float(z['box']) if 'box' in z else float(self.box.get())
            if self.components is None:self.components=load_preset(self.preset.get(),self.custom_files)
            self.view.set('Vorticity cloud');self._log(f'Loaded actual Euler omega: {p}')
        except Exception as e:messagebox.showerror('Snapshot error',str(e),parent=self.root)

    def open_output(self):
        p=self.worker.output_dir
        if p is None:messagebox.showinfo('Outputs','No GUI run yet.',parent=self.root);return
        if sys.platform=='win32':os.startfile(str(p))
        else:self._log(f'Output folder: {p}')

    def run_coupling(self):
        try:
            cfg=self._safe_config()
        except Exception as exc:
            messagebox.showerror('Invalid setup',str(exc),parent=self.root);return
        self._run_external([sys.executable,'-m','free_euler','coupling','--sigma',str(cfg.sigma),
                            '--rho',str(cfg.density),'--gamma-knot',str(cfg.circulation)])

    def archive_report(self):
        if self.worker.running():
            messagebox.showwarning('ARCHIVE','Finish or stop the active Euler run before archiving.',parent=self.root)
            return
        self._run_external([sys.executable,'-m','free_euler','archive'],timeout=None)

    def _run_external(self,cmd,timeout=210):
        self._log('RUN: '+' '.join(cmd))
        def job():
            try:
                r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
                txt=(r.stdout+'\n'+r.stderr)[-3200:]
                self.proc_events.put((r.returncode,txt))
            except Exception as e:
                err=repr(e)
                self.proc_events.put((-1,'ERROR: '+err))
        threading.Thread(target=job,daemon=True).start()
    def _finish_external(self,code,txt):self._log(f'Exit code {code}\n{txt}')
    def provider_preflight(self):
        self._run_external([sys.executable,'-m','free_euler','provider-preflight'])
    def provider_import(self):
        cpu=filedialog.askopenfilename(parent=self.root,title='Select Generator v0.4.0 CPU run ZIP (a075_ruban_n*.zip)',filetypes=[('ZIP','*.zip')])
        if not cpu:return
        gpu=filedialog.askopenfilename(parent=self.root,title='Select Generator v0.4.0 Intel Arc run ZIP (a075_ruban_n*.zip)',filetypes=[('ZIP','*.zip')])
        if not gpu:return
        self._run_external([sys.executable,'-m','free_euler','provider-import','--cpu-archive',cpu,'--gpu-archive',gpu,'--require-live'])
    def close(self):
        if self.worker.running() and not messagebox.askyesno('Stop run?','Stop the active Euler run and close?',parent=self.root):return
        self.worker.request_stop();self.root.destroy()

def main():
    root=tk.Tk();EulerDesktop(root);root.mainloop()

if __name__=='__main__':main()
