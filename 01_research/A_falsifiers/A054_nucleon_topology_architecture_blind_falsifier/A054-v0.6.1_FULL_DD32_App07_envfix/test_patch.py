"""Synthetic tests; no GPU or scientific execution is claimed."""
import tempfile,unittest,sys,types,shutil,json,importlib.util
from pathlib import Path
from unittest.mock import patch
import run_full_app07 as r
import numpy as np
import dd32_backend as b

class PatchTests(unittest.TestCase):
    def test_scope_and_report(self):
        import jsonschema
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/'parent';out=Path(t)/'A054_TEST';root.mkdir();out.mkdir();(root/'configs').mkdir()
            for name in ['science_contract.json','gate_plan.json','configs/full.json']:
                shutil.copyfile(SOURCE/name,root/name)
            r.write(out/'RUN_SUMMARY.json',{'execution_status':'SYNTHETIC_TEST','preflight_status':'SYNTHETIC ONLY'})
            r.write(out/'GATE_LEDGER.json',{'records':[{'gate_id':'G6','status':'UNRESOLVED','execution_status':'NOT_EXECUTED','reason':'synthetic missing GPU'}]})
            r.write(out/'DD32_SCREENING.json',{'executed':False,'rows':[],'status':'UNRESOLVED'})
            c=r.report_contract(root,out);schema=APP/'app07/schemas/report_contract_v1.schema.json'
            jsonschema.Draft202012Validator(json.loads(schema.read_text())).validate(c)
            self.assertEqual(next(g for g in c['gates'] if g['id']=='G6')['status'],'NOT_EXECUTED');self.assertEqual(c['framework']['version'],'1.1.2 RC2 GPU_AUTOENV');self.assertNotEqual(c['conclusion']['scientific_status'],'CERTIFIED')
            # Second synthetic fixture, explicitly not hardware evidence.
            r.write(out/'DD32_SCREENING.json',{'executed':True,'rows':[{'static_seed_id':'TEST','completed':True,'optimizer_numerically_resolved':True,'gpu_pair_calls':8,'common_state_gradient_scaled_error':1e-8,'history':[{'iteration':0,'energy':2.0,'stationarity':.2},{'iteration':1,'energy':1.9,'stationarity':.1}]}],'status':'PASS'})
            r.write(out/'GATE_LEDGER.json',{'records':[{'gate_id':'G6','status':'PASS','execution_status':'EXECUTED','reason':'SYNTHETIC TEST ONLY'}]})
            c=r.report_contract(root,out);jsonschema.Draft202012Validator(json.loads(schema.read_text())).validate(c);self.assertEqual(len(c['series']),2)
            api_path=APP/'app07/api.py'
            if api_path.is_file():
                spec=importlib.util.spec_from_file_location('app07_api_test',api_path);api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api);api.SCHEMA=schema;api.validate_contract(c)
            r.write(out/'report_contract.json',c);self.assertTrue(r.archive(out).is_file())
    def test_gpu_context_restores_on_error(self):
        s=types.ModuleType('a054_state.selector');d=types.ModuleType('a054_state.dynamics');s.energy_matrix=lambda:1;d.energy_matrix=lambda:2;pkg=types.ModuleType('a054_state');pkg.selector=s;pkg.dynamics=d
        w=types.SimpleNamespace(energy_matrix=lambda:3)
        with patch.dict(sys.modules,{'a054_state':pkg,'a054_state.selector':s,'a054_state.dynamics':d}):
            with self.assertRaises(RuntimeError):
                with b.use_gpu_energy(w):
                    self.assertEqual(s.energy_matrix(),3);self.assertEqual(d.energy_matrix(),3);raise RuntimeError('mock error')
            self.assertEqual(s.energy_matrix(),1);self.assertEqual(d.energy_matrix(),2)
    def test_wrong_framework_fails(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'PACKAGE_MANIFEST.json').write_text('{}');self.assertRaises(RuntimeError,r.verify_framework,p)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--workbench',type=Path,default=r.DEFAULT_WB);p.add_argument('--instance');p.add_argument('--app07',type=Path);p.add_argument('--source-fixture',type=Path);a=p.parse_args();SOURCE=a.source_fixture or r.locate(a.workbench.resolve(),a.instance);APP=a.app07 or a.workbench/r.APP_REL;unittest.main(argv=[sys.argv[0]])
