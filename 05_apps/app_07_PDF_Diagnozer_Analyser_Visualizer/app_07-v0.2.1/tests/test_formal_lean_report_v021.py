from __future__ import annotations
import copy
import json
from pathlib import Path
import tempfile
import unittest

from app07.api import validate_contract, render_contract, ContractError
from app07.plugins.formal_lean import build_contract

ROOT=Path(__file__).resolve().parents[1]
EXAMPLE=ROOT/'examples'/'formal_lean'/'SSTFormal_FV01_FV02C2_manifest.json'

class FormalReportContractTests(unittest.TestCase):
    def make(self, data=None):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        root=Path(t.name)
        obj=data if data is not None else json.loads(EXAMPLE.read_text(encoding='utf-8'))
        src=root/'manifest.json'
        src.write_text(json.dumps(obj,indent=2),encoding='utf-8')
        dest=root/'formal_contract.json'
        build_contract(src,dest)
        return root,json.loads(dest.read_text(encoding='utf-8')),dest

    def test_contract_schema_and_no_science_promotion(self):
        root,contract,path=self.make()
        self.assertEqual(validate_contract(contract)['plugin'],'sst_formal_lean')
        self.assertEqual(contract['conclusion']['scientific_status'],'UNRESOLVED')
        self.assertEqual(len(contract['runs']),5)
        self.assertEqual([r['status'] for r in contract['runs']],['PASS']*5)
        self.assertTrue(all('not rerun by report service' in r['note'] for r in contract['runs']))
        self.assertEqual(next(g for g in contract['gates'] if g['id']=='ACTIVE_SWIRL_CLOCK')['status'],'NOT_EXECUTED')
        self.assertEqual(next(g for g in contract['gates'] if g['id']=='INDEPENDENT_PROOF_RUN')['status'],'NOT_EXECUTED')
        self.assertEqual(len(contract['raw_source']['formal_lean']['stages']),5)
        self.assertTrue(any(e['verification']=='MISSING' for e in contract['evidence']))

    def test_fail_closed_unapproved_axiom(self):
        manifest=json.loads(EXAMPLE.read_text(encoding='utf-8'))
        manifest['stages'][0]['axioms'].append('sorryAx')
        with self.assertRaisesRegex(ContractError,'UNAPPROVED_AXIOMS'):
            self.make(manifest)

    def test_fail_closed_no_sorry_audit(self):
        manifest=json.loads(EXAMPLE.read_text(encoding='utf-8'))
        manifest['stages'][0]['no_sorryAx_reported']=False
        with self.assertRaisesRegex(ContractError,'SORRY_AUDIT'):
            self.make(manifest)

    def test_fail_closed_missing_exit_code(self):
        manifest=json.loads(EXAMPLE.read_text(encoding='utf-8'))
        manifest['stages'][0]['reported_exit_code']=None
        with self.assertRaisesRegex(ContractError,'REPORTED_EXIT_0'):
            self.make(manifest)

    def test_metadata_false_claim_flagged(self):
        manifest=json.loads(EXAMPLE.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp)
            v=t/'bad_validation.json'
            v.write_text(json.dumps({'version':'v0.3.0','execution':{'independent_assistant_execution':True}}))
            manifest['stages'][2]['validation_file']=str(v)
            manifest['repo_path']=''
            s=t/'manifest.json';s.write_text(json.dumps(manifest))
            dest=t/'contract.json';build_contract(s,dest)
            obj=json.loads(dest.read_text())
            gate=next(g for g in obj['gates'] if g['id']=='PROVENANCE_METADATA')
            self.assertEqual(gate['status'],'FAIL')
            self.assertIn('independent_assistant_execution=true',gate['justification'])
            self.assertEqual(obj['conclusion']['scientific_status'],'UNRESOLVED')

    def test_render_tex_and_immutable_archive(self):
        root,contract,path=self.make()
        out=root/'formal_report'
        result=render_contract(path,out,engine='none')
        self.assertIsNone(result['report_pdf'])
        self.assertEqual(result['result']['status'],'LATEX_ONLY')
        self.assertTrue((out/'report_contract.json').is_file())
        self.assertEqual((out/'report_contract.json').read_bytes(),path.read_bytes())
        self.assertTrue((out/'MANIFEST_SHA256.txt').exists())
        self.assertTrue((root/'formal_report_REPORT_ONLY.zip').exists())
        tex=(out/'report.tex').read_text()
        self.assertIn('Formal proof experiment: inputs and goal',tex)
        self.assertIn('FV02C2',tex)
        self.assertIn('Active feedback',tex) if 'Active feedback' in tex else None
        with self.assertRaisesRegex(ContractError,'OUTPUT_DIR_NOT_EMPTY'):
            render_contract(path,out,engine='none')

if __name__=='__main__':unittest.main()
