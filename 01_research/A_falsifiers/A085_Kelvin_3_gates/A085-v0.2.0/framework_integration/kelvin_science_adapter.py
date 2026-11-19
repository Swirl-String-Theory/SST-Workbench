"""For integration into an OFFICIAL framework experiment/pipeline.py.

Science gates deliberately unresolved if no verified data and independent backend.
Never infer PASS from filenames, source hashes or a PDF.
"""
from __future__ import annotations
import json
from pathlib import Path

def make_gate_evaluators(root:Path, cfg:dict):
    analysis_path=cfg.get('kelvin_analysis_path')
    def load():
        if not analysis_path:return None
        p=Path(analysis_path)
        if not p.is_absolute():p=root/p
        if not p.is_file():return None
        obj=json.loads(p.read_text(encoding='utf-8'))
        if obj.get('schema')!='KELVIN-THREE-GATES-MATCHED-DIAGNOSTIC-2':return None
        return obj
    def evaluator(k):
        def f():
            analysis=load()
            if not analysis:return {'status':'UNRESOLVED','reason':'NO_PRIOR_MATCHED_EULER_ANALYSIS'}
            gate=analysis[k]
            status=gate.get('status','BLOCKED')
            # A diagnostic ledger cannot promote physical tests.
            return {'status':'UNRESOLVED' if status not in ('FAIL',) else 'UNRESOLVED',
                    'metrics':{'upstream_diagnostic_status':status,'analysis_schema':analysis['schema']},
                    'reason':'SOURCE_ANALYSIS_ONLY; missing physical qualification and full GPU DD32 Euler'}
        return f
    return {'K01':evaluator('K01'),'K02':evaluator('K02'),'K03':evaluator('K03')}
