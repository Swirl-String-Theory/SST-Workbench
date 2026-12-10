"""Synthetic-only adapter tests. No SST evidence or backend certification."""
import argparse,importlib.util,json,shutil,tempfile,unittest,sys
from pathlib import Path
import run_full_app07 as r

class AdapterTest(unittest.TestCase):
    def test_contract(self):
        import jsonschema
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);root=base/'parent';out=base/'A054_FULL_TEST';root.mkdir();out.mkdir();(root/'configs').mkdir()
            for name in ['science_contract.json','gate_plan.json','FRAMEWORK_SOURCE_PIN.json','configs/full.json']:
                src=SOURCE/name
                if name=='FRAMEWORK_SOURCE_PIN.json': (root/name).write_text('{}');continue
                shutil.copyfile(src,root/name)
            r.write(out/'RUN_SUMMARY.json',{'execution_status':'SYNTHETIC_TEST','preflight_status':'SYNTHETIC ONLY'})
            r.write(out/'GATE_LEDGER.json',{'records':[{'gate_id':'G0','status':'PASS','reason':'synthetic test fixture'},{'gate_id':'G6','status':'UNRESOLVED','execution_status':'NOT_EXECUTED','reason':'no GPU'}]})
            (out/'A054_STATE_SELECTION_RESULTS.jsonl').write_text(json.dumps({'static_seed_id':'TEST','optimizer_numerically_resolved':True,'initial_energy':2,'final_energy':1,'history':[{'iteration':0,'energy':2,'stationarity':.2},{'iteration':1,'energy':1,'stationarity':.04}]})+'\n')
            c=r.report_contract(root,out); schema=APP/'app07/schemas/report_contract_v1.schema.json'
            jsonschema.Draft202012Validator(json.loads(schema.read_text())).validate(c)
            g={x['id']:x for x in c['gates']};self.assertEqual(g['G6']['status'],'NOT_EXECUTED');self.assertEqual(g['G9']['status'],'NOT_EXECUTED');self.assertEqual(c['conclusion']['scientific_status'],'UNRESOLVED');self.assertEqual(len(c['series']),2)
            # Invoke actual downloaded app07 API if available (container test only).
            api_path=APP/'app07/api.py'
            if api_path.is_file():
                spec=importlib.util.spec_from_file_location('app07_api_test',api_path);api=importlib.util.module_from_spec(spec);spec.loader.exec_module(api);api.SCHEMA=schema
                api.validate_contract(c)
                for m in c['methods']:
                    for eq in m['equations']:api.safe_eq(eq['latex'])
                r.write(out/'report_contract.json',c)
                if shutil.which('pdflatex'):
                    res=api.render_contract(out/'report_contract.json',out/'rendered','pdflatex');self.assertTrue(Path(res['report_pdf']).is_file());self.assertTrue(Path(res['contract_pdf']).is_file())
            dest=r.archive(out);self.assertTrue(dest.is_file())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workbench',type=Path,default=r.DEFAULT_WB);p.add_argument('--instance');p.add_argument('--app07',type=Path);a=p.parse_args()
    SOURCE=r.locate(a.workbench.resolve(),a.instance);APP=(a.app07 or a.workbench/r.APP_REL).resolve()
    unittest.main(argv=[sys.argv[0]])
