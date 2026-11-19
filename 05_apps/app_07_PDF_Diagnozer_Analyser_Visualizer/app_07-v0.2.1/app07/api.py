"""Versioned JSON in, immutable scientific evidence and PDF out.

This module must NOT run falsifier kernels, promote gates, or claim science
certification. The future Framework v1.2.0 may invoke it as a subprocess or as
Python API; neither requires framework internals to be imported.
"""
from __future__ import annotations
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from jsonschema import Draft202012Validator

PACKAGE = Path(__file__).resolve().parent
SCHEMA = PACKAGE/'schemas'/'report_contract_v1.schema.json'
ERRORS = ('NOT_EXECUTED', 'NOT_EVALUABLE', 'NOT_EVALUATED', 'UNRESOLVED', 'BLOCKED', 'FAIL')

class ContractError(ValueError):
    pass

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def canonical_json(x):
    return json.dumps(x, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)+'\n'

def validate_contract(contract: dict) -> dict:
    """Validate structure AND scientific status invariants (no auto-promotion)."""
    schema = json.loads(SCHEMA.read_text(encoding='utf-8'))
    failures = sorted(Draft202012Validator(schema).iter_errors(contract), key=lambda e: tuple(str(x) for x in e.path))
    if failures:
        raise ContractError('SCHEMA_INVALID: '+'; '.join(f'{list(e.absolute_path)}: {e.message}' for e in failures[:12]))
    refs = [e['id'] for e in contract['evidence']]
    if len(refs)!=len(set(refs)):
        raise ContractError('DUPLICATE_EVIDENCE_ID')
    all_refs = set(refs)
    for e in contract['evidence']:
        if e['verification']=='VERIFIED_LOCAL_SHA256' and not e.get('sha256'):
            raise ContractError('VERIFIED_EVIDENCE_REQUIRES_SHA256: '+e['id'])
    for collection in ('runs','gates'):
        ids = [x['id'] for x in contract[collection]]
        if len(ids)!=len(set(ids)):
            raise ContractError('DUPLICATE_'+collection.upper()+'_ID')
        for obj in contract[collection]:
            bad = set(obj.get('evidence_refs',[]))-all_refs
            if bad:raise ContractError('UNKNOWN_EVIDENCE_REFERENCE: '+','.join(sorted(bad)))
            if obj['status']=='PASS' and not obj['evidence_refs']:
                raise ContractError('PASS_REQUIRES_EVIDENCE: '+obj['id'])
            if collection=='gates' and obj['status']=='PASS' and not obj['justification'].strip():
                raise ContractError('PASS_REQUIRES_JUSTIFICATION: '+obj['id'])
    for s in contract.get('series',[]):
        if s['source_evidence'] not in all_refs:raise ContractError('SERIES_REQUIRES_SOURCE_EVIDENCE: '+s['name'])
        if len(s['x'])!=len(s['y']) or len(s['x'])<2:raise ContractError('INVALID_SERIES_LENGTH: '+s['name'])
        if not all(math.isfinite(x) for x in s['x']+s['y']):raise ContractError('NONFINITE_SERIES: '+s['name'])
    if contract['conclusion']['scientific_status']=='CERTIFIED':
        if any(g['status']!='PASS' for g in contract['gates']):
            raise ContractError('CERTIFIED_REQUIRES_ALL_GATES_PASS')
        # Certification is never silently inferred by the renderer. A future
        # framework can issue an independently signed/verified certificate.
        raise ContractError('CERTIFIED_REQUIRES_EXTERNAL_FRAMEWORK_ATTESTATION_NOT_SUPPORTED_IN_V1')
    return {'contract_version':contract['contract_version'], 'plugin':contract['family']['plugin'],
            'gates':len(contract['gates']), 'runs':len(contract['runs']),
            'scientific_status':contract['conclusion']['scientific_status']}

def tex_escape(value: Any) -> str:
    v = str(value)
    repl={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#','_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(repl.get(c,c) for c in v)

def s(value):
    return tex_escape(str(value or ''))

def tex_identifier(value, max_chars=16):
    """Preserve the exact ID while forcing visual wraps in longtable cells."""
    words=str(value).split('_')
    chunks=[]
    current=''
    for word in words:
        proposal=(current+'_'+word) if current else word
        if current and len(proposal)>max_chars:
            chunks.append(current+'_')
            current=word
        else:
            current=proposal
    if current:chunks.append(current)
    return r'{\ttfamily\scriptsize '+r'\newline '.join(tex_escape(x) for x in chunks)+'}'

def safe_eq(equation):
    if re.search(r'\\(?:write|openout|read|input|include|usepackage|catcode|immediate|def|newcommand|href|url|includegraphics|special|loop)\b', equation, re.I):
        raise ContractError('UNSAFE_LATEX_EQUATION')
    if len(equation)>3500:raise ContractError('LATEX_EQUATION_TOO_LONG')
    return equation

def chart_gate_status(contract, figdir):
    counts=Counter(x['status'] for x in contract['gates'])
    order=['PASS','SCREENING','FAIL','BLOCKED','NOT_EVALUABLE','NOT_EXECUTED','UNRESOLVED','NOT_EVALUATED']
    keys=[k for k in order if k in counts]
    colors={'PASS':'#27735b','SCREENING':'#d3a453','FAIL':'#b84d46','BLOCKED':'#b76b3c',
            'NOT_EVALUABLE':'#788b9c','NOT_EXECUTED':'#8595a4','UNRESOLVED':'#c39c50','NOT_EVALUATED':'#9ba9b5'}
    fig,ax=plt.subplots(figsize=(8.3,max(2.7,0.43*len(keys)+1.0)))
    ax.barh(keys,[counts[k] for k in keys],color=[colors[k] for k in keys]);ax.invert_yaxis()
    ax.set_xlabel('Number of declared gates');ax.set_title('Framework-reported gate statuses (not re-evaluated)')
    for i,k in enumerate(keys):ax.text(counts[k]+0.08,i,str(counts[k]),va='center')
    ax.set_xlim(0,max(counts.values())+0.9);fig.tight_layout();p=figdir/'gates.png';fig.savefig(p,dpi=165);plt.close(fig);return p

def chart_series(contract,figdir):
    paths=[]
    for i,ser in enumerate(contract.get('series',[])):
        fig,ax=plt.subplots(figsize=(8,3.7));ax.plot(ser['x'],ser['y'],marker='o',markersize=3,lw=1.5)
        ax.set_title(ser['name']);ax.set_xlabel(ser['x_label']);ax.set_ylabel(ser['y_label']);ax.grid(alpha=.2)
        fig.tight_layout();p=figdir/f'series_{i:02}.png';fig.savefig(p,dpi=160);plt.close(fig)
        paths.append((p,ser));
    return paths

def header(contract,title,contract_hash):
    return '\n'.join([
        r'\documentclass[11pt,a4paper]{article}',
        r'\usepackage[T1]{fontenc}',r'\usepackage[utf8]{inputenc}',r'\usepackage{lmodern}',
        r'\usepackage{geometry}',r'\geometry{margin=22mm}',
        r'\usepackage{amsmath,amssymb,graphicx,booktabs,longtable,array,xcolor,hyperref,listings}',
        r'\usepackage{microtype}',
        r'\hypersetup{colorlinks=true,urlcolor=blue,linkcolor=black}',
        r'\definecolor{deepblue}{RGB}{24,53,74}',
        r'\lstset{basicstyle=\ttfamily\tiny,breaklines=true,breakatwhitespace=false,columns=fullflexible,showstringspaces=false,keepspaces=true,frame=single}',
        r'\setlength{\parskip}{5pt}',r'\setlength{\parindent}{0pt}',r'\emergencystretch=3em',
        r'\begin{document}',
        r'\begin{center}',r'{\LARGE\bfseries '+tex_escape(title)+r'}\\[8pt]',
        r'{\large SST Workbench Research Reporting Service (app\_07 v0.2.1)}\\[6pt]',
        r'{\color{deepblue}\bfseries REPORT ONLY / NO SCIENTIFIC STATUS PROMOTION}\\[8pt]',
        r'\end{center}',
        r'\noindent\textbf{Family:} '+s(contract['family']['catalog_id'])+r' / '+s(contract['family']['version'])+r'\quad\textbf{Plugin:} '+s(contract['family']['plugin'])+r'\\',
        r'\textbf{Framework (claimed):} '+s(contract['framework']['name'])+r' '+s(contract['framework']['version'])+r'\quad\textbf{Scientific status:} '+s(contract['conclusion']['scientific_status'])+r'\\',
        r'\textbf{Input contract SHA-256:} {\ttfamily\scriptsize '+contract_hash+r'}',
        r'\bigskip\hrule\bigskip'])


def tex_softbreak(value: Any, length=15):
    """Monospaced identifier that can wrap inside narrow LaTeX table cells."""
    v = str(value or '')
    bits = [v[i:i+length] for i in range(0, len(v), length)] or ['']
    return r'{\ttfamily\scriptsize ' + r'\allowbreak{}'.join(tex_escape(b) for b in bits) + '}'


def tex_flow(value: Any, max_word=22):
    """Escaped prose with soft breaks in unusually long identifiers."""
    pieces = re.split(r'(\s+)', str(value if value is not None else 'NOT SUPPLIED'))
    result=[]
    for piece in pieces:
        if len(piece)>max_word and not piece.isspace():
            units=[piece[i:i+max_word] for i in range(0,len(piece),max_word)]
            result.append(r'\allowbreak{}'.join(tex_escape(x) for x in units))
        else:
            result.append(tex_escape(piece))
    return ''.join(result)


def render_formal_sections(contract):
    """Additional full-fidelity Formal Verification sections. Never change statuses."""
    if contract['family']['plugin']!='sst_formal_lean':
        return []
    formal=contract.get('raw_source',{}).get('formal_lean',{})
    stages=formal.get('stages',[])
    inputs=formal.get('project_inputs',{})
    parts=[r'\section{Formal proof experiment: inputs and goal}',
      r'\textbf{Repository (source-reported):} '+s(formal.get('repo_path','NOT SUPPLIED'))+r'\par',
      r'\textbf{Git repository inspected locally by reporter:} '+tex_escape(str(formal.get('repo_git_available',False)))+r'\par',
      r'\textbf{Manifest source SHA-256:} '+tex_softbreak(formal.get('source_manifest_sha256',''),16)+r'\par',
      r'\textbf{Audit interpretation:} '+s(formal.get('evidence_note',''))+r'\par',
      r'\subsection{Complete declared experimental inputs}',
      r'\begin{longtable}{>{\raggedright\arraybackslash}p{.27\textwidth}>{\raggedright\arraybackslash}p{.63\textwidth}}\toprule Input & Value \\\midrule\endhead']
    for key,value in inputs.items():
        val=canonical_json(value).strip() if isinstance(value,(list,dict)) else str(value)
        parts.append(tex_flow(key)+' & '+tex_flow(val)+r'\\')
    parts.append(r'\bottomrule\end{longtable}')
    goals=formal.get('goals',[])
    if goals:
        parts.append(r'\subsection{Declared goals and pass criteria}')
        for g in goals:parts.append(r'\noindent\textbullet\ '+s(g)+r'\par')
    parts.extend([r'\section{Formal proof stage matrix and results}',
      r'\small\begin{longtable}{>{\raggedright\arraybackslash}p{.12\textwidth}>{\raggedright\arraybackslash}p{.14\textwidth}>{\raggedright\arraybackslash}p{.18\textwidth}>{\raggedright\arraybackslash}p{.18\textwidth}>{\raggedright\arraybackslash}p{.25\textwidth}}\toprule Stage & Version & Commit & Lean status & Build script \\\midrule\endhead'])
    for stage in stages:
        parts.append(s(stage['id'])+' & '+s(stage.get('version'))+' & '+s(stage.get('commit'))+' & '+
          s('PASS (reported)' if str(stage.get('reported_status','')).startswith('PASS_LOCAL_LEAN') else stage.get('reported_status'))+' & '+tex_softbreak(stage.get('build_script'))+r'\\')
    parts.extend([r'\bottomrule\end{longtable}\normalsize'])
    for stage in stages:
        parts.extend([r'\subsection{'+s(stage['id'])+' -- '+s(stage.get('version',''))+'}',
          r'\textbf{Objective:} '+s(stage.get('goal',''))+r'\par',
          r'\textbf{Declared result:} '+s(stage.get('result',''))+r'\par',
          r'\textbf{Branch:} '+s(stage.get('branch',''))+r'\par',
          r'\textbf{Commit:} '+s(stage.get('commit',''))+r'\par',
          r'\textbf{Reported exit code:} '+tex_escape(str(stage.get('reported_exit_code')))+r'; \textbf{No sorryAx claimed:} '+s(stage.get('no_sorryAx_reported'))+r'\par',
          r'\textbf{Allowed-axiom audit (source-reported):} '+s(', '.join(stage.get('axioms',[])))+r'\par',
          r'\textbf{Local git object / branch head check:} '+tex_escape(str(stage.get('git_object_match')))+' / '+tex_escape(str(stage.get('branch_head_match')))+r'\par',
          r'\textbf{Build log:} '+tex_softbreak(stage.get('build_log') or 'NOT SUPPLIED')+r'\par',
          r'\textbf{Validation record:} '+tex_softbreak(stage.get('validation_file') or 'NOT SUPPLIED')+r'\par',
          r'\textbf{Declared assumptions:}\par'])
        for a in stage.get('assumptions',[]):parts.append(r'\noindent\textbullet\ '+s(a)+r'\par')
        parts.append(r'\textbf{Lean theorem names:}')
        for t in stage.get('theorems',[]):parts.append(r'\noindent '+tex_softbreak(t,24)+r'\par')
        if stage.get('remarks'):parts.append(r'\textbf{Repair/notes:} '+s(stage['remarks'])+r'\par')
    parts.extend([r'\section{Evidence inventory with checksums}',
      r'\footnotesize\begin{longtable}{>{\raggedright\arraybackslash}p{.23\textwidth}>{\raggedright\arraybackslash}p{.22\textwidth}>{\raggedright\arraybackslash}p{.46\textwidth}}\toprule Evidence & Verification & SHA-256 (when local file exists) \\\midrule\endhead'])
    for e in contract['evidence']:
        parts.append(tex_identifier(e['id'],14)+' & '+tex_identifier(e['verification'],12)+' & '+
                     tex_softbreak(e.get('sha256') or 'NOT AVAILABLE',16)+r'\\')
    parts.extend([r'\bottomrule\end{longtable}\normalsize',
      r'\section{Epistemic boundary}',
      'Source-reported local Lean acceptance is distinct from independent kernel rerunning. '
      'A PDF report is not a theorem checker and must not certify SST physics. '
      'FV01--FV02 concern passive time reparameterization of a given Euler field; '
      'active hydrodynamic feedback, spatially varying operational time, and '
      'finite-core Ruban stability are not established by this result.'])
    return parts

def render_report_tex(contract,hash_value,figure_data,output,standalone_contract=False):
    title='Original JSON research contract (verbatim)' if standalone_contract else contract.get('report_options',{}).get('title',contract['family']['title'])
    parts=[header(contract,title,hash_value)]
    if not standalone_contract:
        parts.extend([r'\section{Research question, hypotheses and scope}',
          r'\textbf{Research question:} '+s(contract['research']['question'])+'\n\n',
          r'\textbf{Hypothesis:} '+s(contract['research']['hypothesis'])+'\n\n',
          r'\textbf{Falsification criterion:} '+s(contract['research']['falsification_criterion'])+'\n\n',
          s(contract['research'].get('scope','')),
          r'\section{Source identity and provenance}',
          r'\textbf{Framework evidence:} '+s(contract['framework']['verification_status'])+'. '+r'\par',
          r'\textbf{Reporter role:} '+s(contract['framework']['reporter_role'])+'.',
          r'\begin{longtable}{>{\raggedright\arraybackslash}p{.22\textwidth}>{\raggedright\arraybackslash}p{.23\textwidth}>{\raggedright\arraybackslash}p{.45\textwidth}}\toprule Evidence & Verification & Origin\\\midrule\endhead'])
        for e in contract['evidence']:
            orig=e['origin']
            if len(orig)>43:orig='.../'+Path(orig).name+' (full path in JSON)'
            parts.append(tex_identifier(e['id'],14)+' & '+tex_identifier(e['verification'],14)+' & '+tex_flow(orig,18)+r'\\')
        parts.extend([r'\bottomrule\end{longtable}'])
        parts.extend(render_formal_sections(contract))
        parts.append(r'\section{Methods and mathematical definitions}')
        for m in contract['methods']:
            parts.extend([r'\subsection{'+s(m['name'])+'}',s(m['description'])])
            for eq in m['equations']:
                parts.extend([r'\begin{equation}',safe_eq(eq['latex']),r'\end{equation}',
                  r'\textit{Equation classification:} '+s(eq['status'])+'. '+s(eq.get('caption',''))])
        parts.extend([r'\section{Recorded run inventory}',
            r'\begin{longtable}{>{\raggedright\arraybackslash}p{.23\textwidth}>{\raggedright\arraybackslash}p{.18\textwidth}>{\raggedright\arraybackslash}p{.16\textwidth}>{\raggedright\arraybackslash}p{.32\textwidth}}\toprule Run ID & Backend & Status & Note\\\midrule\endhead'])
        for r in contract['runs']:
            parts.append(tex_identifier(r['id'],14)+' & '+s(r['backend'])+' & '+tex_identifier(r['status'],14)+' & '+s((r.get('note','') or 'See JSON contract')[:92])+r'\\')
        parts.extend([r'\bottomrule\end{longtable}',r'\section{Evidence-backed results and gates}',
            r'\begin{center}\includegraphics[width=.92\linewidth]{figures/gates.png}\end{center}',
            r'\begin{longtable}{>{\raggedright\arraybackslash}p{.29\textwidth}>{\raggedright\arraybackslash}p{.19\textwidth}>{\raggedright\arraybackslash}p{.42\textwidth}}\toprule Gate & Imported verdict & Justification\\\midrule\endhead'])
        for g in contract['gates']:
            parts.append(tex_identifier(g['id'],15)+' & '+tex_identifier(g['status'],14)+' & '+s((g['justification'] or 'No explanation supplied')[:210])+r'\\')
        parts.extend([r'\bottomrule\end{longtable}'])
        if figure_data['series']:
            parts.append(r'\section{Measured time series and figures}')
            for path,ser in figure_data['series']:
                parts.extend([r'\begin{figure}[htbp]\centering\includegraphics[width=.92\linewidth]{figures/'+path.name+r'}',
                   r'\caption{'+s(ser['name'])+'; evidence: '+s(ser['source_evidence'])+'. '+s(ser.get('note',''))+'}',r'\end{figure}'])
            parts.append(r'\clearpage')
        else:
            parts.extend([r'\section{Time-series availability}',
              'No measured numeric time-series array was supplied in the mandatory contract. '
              'A synthetic saturation curve or retrospective fit has therefore not been invented.'])
        parts.extend([r'\section{Conclusion, limitations and recommended experiments}',
          r'\textbf{Framework-supplied scientific status:} '+s(contract['conclusion']['scientific_status'])+'. '+r'\par',
          r'\textbf{Observed:} '+s(contract['conclusion']['observed'])+'. '+r'\par',
          r'\textbf{Unresolved:} '+s(contract['conclusion']['unresolved'])+'. '+r'\par',
          r'\textbf{Next falsifiable experiment:} '+s(contract['conclusion']['next_experiment'])+'.',
          r'\subsection{Limitations}'])
        for limit in contract['conclusion'].get('limitations',[]):parts.append(r'\noindent\textbullet\ '+s(limit)+r'\par')
        parts.extend([r'\section{References}',r'\begin{thebibliography}{99}'])
        for r in contract['references']:
            parts.append(r'\bibitem{'+re.sub('[^A-Za-z0-9:-]','',r['key'])+'} '+s(r['citation']))
        parts.append(r'\end{thebibliography}')
    parts.extend([r'\clearpage\appendix',
                  r'\section{Complete, verbatim machine-readable report contract}',
                  'The JSON below is included in full, with no omitted keys or sampled values. '
                  'Its source file is also included byte-for-byte in the report package. '
                  'This document does not validate the scientific claims independently.',
                  r'\lstinputlisting{report_contract.json}',r'\end{document}'])
    output.write_text('\n'.join(parts),encoding='utf-8')
    return output

def compile_pdf(texfile,engine):
    if engine=='none':return None
    if engine not in ('pdflatex','lualatex'):raise ContractError('UNSUPPORTED_LATEX_ENGINE')
    if not shutil.which(engine):raise ContractError('LATEX_ENGINE_NOT_INSTALLED: '+engine)
    proc=subprocess.run([engine,'-no-shell-escape','-interaction=nonstopmode','-halt-on-error',texfile.name],cwd=texfile.parent,capture_output=True,text=True,timeout=120)
    if proc.returncode or not texfile.with_suffix('.pdf').is_file():
        log=texfile.with_suffix('.log')
        tail=(log.read_text(errors='replace') if log.exists() else proc.stdout)[-2500:]
        raise ContractError('LATEX_COMPILATION_FAILED: '+tail)
    return texfile.with_suffix('.pdf')

def render_contract(contract_path: str|Path, output_dir: str|Path, engine='pdflatex', report_only=True) -> dict:
    """Safe, synchronous request for Framework 1.2.0+; no kernel execution."""
    path=Path(contract_path).expanduser().resolve()
    if not path.is_file():raise ContractError('CONTRACT_JSON_REQUIRED: '+str(path))
    raw=path.read_bytes()
    try:obj=json.loads(raw.decode('utf-8'))
    except Exception as exc:raise ContractError('JSON_PARSE_ERROR: '+str(exc)) from exc
    info=validate_contract(obj)
    out=Path(output_dir).expanduser().resolve()
    if out.exists() and list(out.iterdir()):raise ContractError('OUTPUT_DIR_NOT_EMPTY_OR_IMMUTABLE: '+str(out))
    out.mkdir(parents=True,exist_ok=True)
    try:
        # Preserve the ORIGINAL input bytes, never silently normalized.
        (out/'report_contract.json').write_bytes(raw)
        figs=out/'figures';figs.mkdir()
        gatesfig=chart_gate_status(obj,figs)
        seriesfig=chart_series(obj,figs)
        figure_data={'gates':gatesfig,'series':seriesfig}
        tex=render_report_tex(obj,sha256(raw),figure_data,out/'report.tex')
        contract_tex=render_report_tex(obj,sha256(raw),figure_data,out/'contract.tex',standalone_contract=True)
        pdf=compile_pdf(tex,engine); contract_pdf=compile_pdf(contract_tex,engine)
        result={'schema':'SST-APP07-REPORT-RESULT-1','status':'GENERATED' if pdf else 'LATEX_ONLY',
                'contract_schema_version':'1.0.0','family':obj['family']['catalog_id'],'plugin':obj['family']['plugin'],
                'scientific_status_unchanged':obj['conclusion']['scientific_status'],
                'source_contract_sha256':sha256(raw),'report_pdf':pdf.name if pdf else None,
                'contract_pdf':contract_pdf.name if contract_pdf else None,
                'report_tex':tex.name,'contract_tex':contract_tex.name,
                'gates':info['gates'],'runs':info['runs'],
                'framework_certification_performed':False,
                'physics_computation_performed':False,
                'generated_at_utc':datetime.now(timezone.utc).isoformat()}
        (out/'REPORT_RESULT.json').write_text(canonical_json(result),encoding='utf-8')
        files=sorted(x for x in out.rglob('*') if x.is_file() and x.suffix not in ('.aux','.log','.out','.toc') and x.name!='MANIFEST_SHA256.txt')
        (out/'MANIFEST_SHA256.txt').write_text(''.join(f'{sha256(f.read_bytes())}  {f.relative_to(out).as_posix()}\n' for f in files),encoding='utf-8')
        if report_only:
            bundle=out.parent/(out.name+'_REPORT_ONLY.zip')
            if bundle.exists():raise ContractError('REPORT_ARCHIVE_EXISTS: '+str(bundle))
            with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for p in files+[out/'MANIFEST_SHA256.txt']:
                    z.write(p,p.relative_to(out).as_posix())
            (out.parent/(bundle.name+'.sha256')).write_text(sha256(bundle.read_bytes())+'  '+bundle.name+'\n',encoding='ascii')
            result['report_only_zip']=str(bundle)
        return {'output_dir':str(out),'report_pdf':str(pdf) if pdf else None,'contract_pdf':str(contract_pdf) if contract_pdf else None,
                'contract_sha256':sha256(raw),'result':result}
    except Exception:
        # If latex fails, expose failed evidence but not a fictitious report.
        (out/'REPORT_FAILURE.json').write_text(canonical_json({'schema':'SST-APP07-REPORT-FAILURE-1','status':'ERROR','source_contract_sha256':sha256(raw)}),encoding='utf-8')
        raise
