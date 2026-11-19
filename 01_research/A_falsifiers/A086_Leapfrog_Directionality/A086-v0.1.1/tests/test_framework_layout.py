"""Regression: frozen Framework v1.1.2 has both flat RC2 and embedded layouts.

Fixtures are synthetic for validating verifier logic ONLY; they do not certify
any real Framework or Euler simulation. Production still uses pinned hashes.
"""
from __future__ import annotations
import hashlib,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from main import verify_framework_tree,FRAMEWORK_FREEZE_SHA,FRAMEWORK_MANIFEST_SHA,sha,ROOT

class FrameworkLayoutTests(unittest.TestCase):
    def create_fixture(self,base,embedded=False):
        fw=base/'framework'
        rt=fw/'_sst_runtime' if embedded else fw
        rt.mkdir(parents=True,exist_ok=True)
        files=[]
        for i in range(163):
            rel=f'sst_falsifier/demo_{i:03}.py'
            f=rt/rel
            f.parent.mkdir(parents=True,exist_ok=True)
            payload=f'fake source file {i} for regression only\n'.encode()
            f.write_bytes(payload)
            files.append({'path':rel,'size':len(payload),'sha256':hashlib.sha256(payload).hexdigest()})
        manifest={'schema':'SST-FRAMEWORK-DISTRIBUTION-MANIFEST-1',
                  'version':'1.1.2','file_count':163,'files':files}
        mb=json.dumps(manifest,sort_keys=True).encode()
        (rt/'PACKAGE_MANIFEST.json').write_bytes(mb)
        a={'schema':'SST-FRAMEWORK-CANONICAL-FREEZE-2',
           'version':'1.1.2','status':'CANONICAL_FROZEN','source_files_verified':163,
           'package_manifest_sha256':hashlib.sha256(mb).hexdigest()}
        af=base/'attestation.json';af.write_text(json.dumps(a))
        return fw,rt,af

    def test_bundled_v112_attestation_is_pinned(self):
        receipt=ROOT/'contracts/FRAMEWORK_CANONICAL_FREEZE.json'
        self.assertEqual(sha(receipt),FRAMEWORK_FREEZE_SHA)
        frozen=json.loads(receipt.read_text())
        self.assertEqual(frozen['package_manifest_sha256'],FRAMEWORK_MANIFEST_SHA)

    def test_flat_distribution_163_sources(self):
        with tempfile.TemporaryDirectory() as td:
            fw,rt,a=self.create_fixture(Path(td))
            r=verify_framework_tree(fw,a,require_pin=False)
            self.assertEqual(r['status'],'VERIFIED_SOURCE')
            self.assertEqual(r['checked'],163)
            self.assertEqual(r['layout'],'FLAT_RC2_SOURCE')
            self.assertEqual(r['framework_CERTIFY'],'NOT_EXECUTED')

    def test_embedded_distribution_163_sources(self):
        with tempfile.TemporaryDirectory() as td:
            fw,rt,a=self.create_fixture(Path(td),embedded=True)
            r=verify_framework_tree(fw,a,require_pin=False)
            self.assertEqual(r['status'],'VERIFIED_SOURCE')
            self.assertEqual(r['layout'],'EMBEDDED__SST_RUNTIME')

    def test_source_mutation_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            fw,rt,a=self.create_fixture(Path(td))
            (rt/'sst_falsifier/demo_000.py').write_text('tampered')
            r=verify_framework_tree(fw,a,require_pin=False)
            self.assertEqual(r['status'],'FAILED_SOURCE_HASH')
            self.assertIn('sst_falsifier/demo_000.py',r['failed'])

    def test_manifest_mutation_fail_closed(self):
        with tempfile.TemporaryDirectory() as td:
            fw,rt,a=self.create_fixture(Path(td))
            with (rt/'PACKAGE_MANIFEST.json').open('ab') as f:f.write(b'\n')
            self.assertEqual(verify_framework_tree(fw,a,require_pin=False)['status'],'FAILED_PACKAGE_MANIFEST_HASH')

if __name__=='__main__':unittest.main()
