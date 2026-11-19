"""Convenient desktop launcher; not a numerical Euler interface."""
from __future__ import annotations
import os,threading,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from .cli import make_report,DEFAULT_SEED

def launch():
    root=tk.Tk();root.title('Euler 3D | Diagnoser - Analyser - PDF Visualizer v0.1.0')
    root.geometry('835x640');root.minsize(660,530)
    root.configure(bg='#13273b')
    style=ttk.Style()
    try:style.theme_use('clam')
    except tk.TclError:pass
    style.configure('TFrame',background='#13273b')
    style.configure('TLabel',background='#13273b',foreground='#f0f4f8',font=('Segoe UI',10))
    style.configure('TButton',padding=(10,7),font=('Segoe UI',10))
    style.configure('TEntry',padding=5)
    frame=ttk.Frame(root,padding=18);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='Euler 3D | POST-HOC SCIENTIFIC REPORT',font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(0,5))
    ttk.Label(frame,text='Metadata-only ZIPs, full run ZIPs or output folders. Full NPZ arrays are never opened.').pack(anchor='w')
    ttk.Label(frame,text='1. Select run sources (one or multiple)',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(16,5))
    srcframe=ttk.Frame(frame);srcframe.pack(fill='both',expand=True)
    listbox=tk.Listbox(srcframe,height=8,bg='#f4f8fb',selectbackground='#36769e',exportselection=False,font=('Consolas',9))
    listbox.pack(side='left',fill='both',expand=True)
    bar=ttk.Scrollbar(srcframe,orient='vertical',command=listbox.yview);bar.pack(side='right',fill='y');listbox.config(yscrollcommand=bar.set)
    row=ttk.Frame(frame);row.pack(fill='x',pady=6)
    def add_files():
        for p in filedialog.askopenfilenames(title='Run ZIP or REPORT_ONLY ZIP',filetypes=[('ZIP archives','*.zip'),('All files','*.*')]):listbox.insert('end',p)
    def add_folder():
        p=filedialog.askdirectory(title='Simulator output directory')
        if p:listbox.insert('end',p)
    def remove():
        for i in reversed(listbox.curselection()):listbox.delete(i)
    ttk.Button(row,text='+ ZIP archive(s)',command=add_files).pack(side='left',padx=(0,6))
    ttk.Button(row,text='+ Output directory',command=add_folder).pack(side='left',padx=(0,6))
    ttk.Button(row,text='Remove selected',command=remove).pack(side='left')
    def browse_entry(e,kind):
        p=filedialog.askopenfilename(filetypes=[('XYZ coordinates','*.xyz')]) if kind=='file' else filedialog.askdirectory()
        if p:e.delete(0,'end');e.insert(0,p)
    for label,default,kind in [('2. Seed XYZ (equal-scale 3D plot)',str(DEFAULT_SEED),'file'),('3. Report output folder',str(Path.cwd()/'Euler3D_Detailed_Analysis'),'dir')]:
        ttk.Label(frame,text=label,font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(8,2))
        r=ttk.Frame(frame);r.pack(fill='x')
        e=ttk.Entry(r);e.insert(0,default);e.pack(side='left',fill='x',expand=True)
        ttk.Button(r,text='Browse',command=lambda e=e,kind=kind:browse_entry(e,kind)).pack(side='right',padx=(8,0))
        if kind=='file':seed=e
        else:out=e
    c=ttk.Frame(frame);c.pack(fill='x',pady=(13,8))
    ttk.Label(c,text='Compile engine:').pack(side='left')
    eng=tk.StringVar(value='pdflatex')
    box=ttk.Combobox(c,textvariable=eng,values=('pdflatex','lualatex','none'),width=12,state='readonly');box.pack(side='left',padx=8)
    audit=tk.BooleanVar(value=False)
    ttk.Checkbutton(frame,text='Optional: analyse actual full 3D NPZ fields (uses RAM and disk; default OFF)',variable=audit).pack(anchor='w',pady=(3,4))
    msg=tk.StringVar(value='Ready. Select the source archives or folders. This tool does not rerun Euler.')
    ttk.Label(frame,textvariable=msg,wraplength=780).pack(anchor='w',pady=(4,8))
    go=ttk.Button(frame,text='GENERATE FULL LaTeX + PDF REPORT')
    go.pack(fill='x',pady=(4,6))
    def do_generate():
        src=listbox.get(0,'end')
        if not src:messagebox.showwarning('Input missing','Choose at least one run ZIP or output folder.');return
        go.config(state='disabled');msg.set('Reading metadata, plotting source geometry, compiling LaTeX ...')
        def runner():
            try:
                r=make_report(src,out.get(),seed.get(),engine=eng.get(),audit_fields=audit.get(),max_field_grid=160,max_memory_gib=4.0)
                def success():
                    go.config(state='normal');msg.set(f"Done: {r['run_count']} run entries. {r['report_pdf'] or r['report_tex']}")
                    if messagebox.askyesno('Report ready','Report generated. Open the output folder?'):
                        target=str(Path(out.get()).resolve())
                        if os.name=='nt':os.startfile(target)
                root.after(0,success)
            except Exception as exc:
                def fail():go.config(state='normal');msg.set(str(exc));messagebox.showerror('Report generation failed',str(exc))
                root.after(0,fail)
        threading.Thread(target=runner,daemon=True).start()
    go.config(command=do_generate)
    root.mainloop()
