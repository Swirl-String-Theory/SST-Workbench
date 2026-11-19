"""Simple UI wrapper over the same API; no independent scientific logic."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
from .api import render_contract
from .plugins.a081 import build_contract as build_a081
from .plugins.euler3d import build_contract as build_euler
from .plugins.formal_lean import build_contract as build_formal

def main():
    root=tk.Tk();root.title('SST Workbench app_07 - Research Report Service v0.2.1')
    root.geometry('780x340');root.configure(bg='#102134')
    outer=ttk.Frame(root,padding=20);outer.pack(fill='both',expand=True)
    ttk.Label(outer,text='Scientific PDF Report - JSON contract required',font=('Segoe UI',13,'bold')).pack(anchor='w',pady=(0,16))
    mode=tk.StringVar(value='JSON contract (.json)')
    ttk.Combobox(outer,state='readonly',width=45,values=['JSON contract (.json)','A081 result_ledger.json','Euler analysis_summary.json','SST Formal stage manifest (.json)'],textvariable=mode).pack(anchor='w',pady=4)
    inp=tk.StringVar();out=tk.StringVar();engine=tk.StringVar(value='pdflatex')
    for label,var,is_dir in [('Evidence/contract',inp,False),('New empty report directory',out,True)]:
        ttk.Label(outer,text=label).pack(anchor='w',pady=(9,2))
        row=ttk.Frame(outer);row.pack(fill='x')
        ttk.Entry(row,textvariable=var).pack(side='left',fill='x',expand=True)
        def select(v=var,d=is_dir):
            f=filedialog.askdirectory() if d else filedialog.askopenfilename(filetypes=[('JSON files','*.json'),('All files','*.*')]);
            if f:v.set(f)
        ttk.Button(row,text='Browse',command=select).pack(side='right',padx=(8,0))
    ttk.Combobox(outer,values=['pdflatex','lualatex','none'],textvariable=engine,state='readonly',width=12).pack(anchor='w',pady=10)
    status=tk.StringVar(value='Ready. JSON has an audit appendix in both PDFs.')
    ttk.Label(outer,textvariable=status,wraplength=700).pack(anchor='w')
    def do():
        try:
            if not inp.get() or not out.get():raise ValueError('Choose an input and an output folder.')
            dest=Path(out.get()).expanduser().resolve()
            if dest.exists() and list(dest.iterdir()):raise ValueError('Output folder must be empty. Choose a new folder.')
            src=Path(inp.get())
            kind=mode.get()
            if kind.startswith('A081'):
                dest.mkdir(parents=True,exist_ok=True)
                # Store generated contract OUTSIDE report directory to keep render fail-closed.
                contract=dest.parent/(dest.name+'_source_contract.json')
                build_a081(src,contract)
            elif kind.startswith('Euler'):
                dest.mkdir(parents=True,exist_ok=True)
                contract=dest.parent/(dest.name+'_source_contract.json')
                build_euler(src,contract)
            elif kind.startswith('SST Formal'):
                dest.mkdir(parents=True,exist_ok=True)
                contract=dest.parent/(dest.name+'_source_contract.json')
                build_formal(src,contract)
            else:contract=src
            result=render_contract(contract,dest,engine.get())
            status.set('Generated: '+str(result['report_pdf'] or result['output_dir']))
            messagebox.showinfo('Report generated','Report: '+str(result['report_pdf'])+'\nOriginal JSON contract is also printed in contract.pdf')
        except Exception as e:
            status.set('FAIL: '+str(e));messagebox.showerror('Report blocked',str(e))
    ttk.Button(outer,text='Validate JSON and generate PDF',command=do).pack(anchor='e',pady=12)
    root.mainloop()
