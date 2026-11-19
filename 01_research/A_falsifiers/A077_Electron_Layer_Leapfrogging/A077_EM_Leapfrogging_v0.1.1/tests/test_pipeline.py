import importlib.util, json, sys, tempfile, unittest, zipfile
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'src'/'pipeline.py'
spec=importlib.util.spec_from_file_location('emlf_pipeline',P)
pipeline=importlib.util.module_from_spec(spec);spec.loader.exec_module(pipeline)

class TestOutputContract(unittest.TestCase):
    def test_output_root_sibling_default(self):
        version=pipeline.HERE
        expected=version.parent/(version.name+'_outputs')
        self.assertNotIn(version,expected.parents)
        self.assertEqual(expected.name,'A077_EM_Leapfrogging_v0.1.1_outputs')
    def test_generator_absence_is_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            d=pipeline.technical_preflight(None,None,Path(td))
            self.assertEqual(d['framework']['status'],'BLOCKED_NOT_RUN')
            self.assertEqual(d['generator']['status'],'BLOCKED_NOT_FOUND')
    def test_generator_version_mismatch_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);(d/'resolver').mkdir();(d/'resolver'/'gpu_run.py').write_text("VERSION='v0.3.0'\n")
            obj=pipeline.technical_preflight(d,None,d/'dummy')
            self.assertEqual(obj['generator']['status'],'BLOCKED_VERSION_MISMATCH')
    def test_archive_hash_and_crc(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);run=root/'A077_EM_Leapfrogging_v0.1.1_20261116T000000Z';run.mkdir()
            (run/'data.json').write_text('{"ok":true}\n')
            z,h=pipeline.bundle_run(run,root)
            self.assertEqual(pipeline.filehash(z),h)
            self.assertTrue(Path(str(z)+'.sha256').is_file())
            with zipfile.ZipFile(z) as a:
                self.assertIsNone(a.testzip())
                m=json.loads(a.read('OUTPUT_MANIFEST.json'))
                self.assertEqual(m['files']['data.json'],pipeline.filehash(run/'data.json'))
    def test_source_output_self_overwrite_refused(self):
        with self.assertRaises(SystemExit) as ctx:
            pipeline.main(['--out-base',str(pipeline.HERE/'outputs')])
        self.assertNotEqual(ctx.exception.code,0)

if __name__=='__main__':unittest.main()
