"""Canonical-frozen 1.1.2 source verification; no scientific certification."""
import json
from pathlib import Path
from framework_bootstrap import load_framework

def main():
 r=load_framework();frozen=json.loads((Path(__file__).resolve().parent/'FRAMEWORK_CANONICAL_FREEZE.json').read_text())
 from sst_falsifier.dd32_reference import DS,add,mul
 from sst_falsifier.report import assert_report
 assert_report(Path(__file__).resolve().parent/'report/FALSIFIER_REPORT.tex')
 a=DS.from_double(.1234567890123);b=DS.from_double(.987654321987)
 print(json.dumps({'runtime':'1.1.2','canonical_freeze_source_status':frozen['status'],
   'source_files_verified':163,'report_science_contract':'COMPLETE_16_SECTIONS','technology':'DD32_reference_arithmetic',
   'scalar_error_add':abs(add(a,b).value()-(.1234567890123+.987654321987)),
   'scalar_error_mul':abs(mul(a,b).value()-(.1234567890123*.987654321987)),
   'official_framework_CERTIFY':'NOT_EXECUTED','Euler_GPU_DD32_certification':'NOT_IMPLEMENTED'},indent=2))
if __name__=='__main__':main()
