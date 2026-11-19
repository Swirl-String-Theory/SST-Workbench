
"""Read-only source checks. Writes create-only audit records beside this script."""
from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,zipfile,subprocess,os
R=Path(r'C:\workspace\projects\SST-Workbench');OUT=Path(__file__).parent
F=R/'05_apps/05_006_VortexSim_ArcA770'
G=R/'04_tools/A_geometry/4_A004_EulerGenerator/EulerTrajectoryResolutionGenerator_v0.4.0'
pins={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def write(n,v):
 with (OUT/n).open('x',encoding='utf-8') as f:json.dump(v,f,indent=2);f.write('\n')
def pin(p):
 pins[str(p.relative_to(R))]={'sha256':sha(p),'bytes':p.stat().st_size}
for p in [R/'10_docs/registry/catalog_index.json',R/'10_docs/registry/family_hierarchy.json',G/'SOURCE_FILE_MANIFEST.json',G/'FRAMEWORK_CANONICAL_FREEZE.json',G/'_sst_runtime/PACKAGE_MANIFEST.json']:
 pin(p)
legacy=[]
for name in ['05_006_Blind_VortexSim_ArcA770','05_006_SST_VortexSim_ArcA770']:
 for p in sorted((F/name).rglob('*')):
  if p.is_file():pin(p);legacy.append(str(p.relative_to(R)))
p=F/'05_006_Blind_VortexSim_ArcA770.zip';pin(p);legacy.append(str(p.relative_to(R)))
with zipfile.ZipFile(p) as z:zipmeta={'members':len(z.infolist()),'bytes':p.stat().st_size,'content_read':False}
releases=[]
for folder in sorted(F.iterdir()):
 if not folder.is_dir() or not (folder/'RELEASE_MANIFEST.json').is_file():continue
 m=read(folder/'RELEASE_MANIFEST.json');pin(folder/'RELEASE_MANIFEST.json')
 key='entries' if 'entries' in m else 'source_files_sha256'
 rows=m[key];errors=[]
 for rel,h in rows.items():
  p=folder/rel
  if Path(rel).is_absolute() or '..' in Path(rel).parts or not p.is_file():errors.append({'path':rel,'error':'MISSING_OR_UNSAFE'});continue
  pin(p)
  if sha(p)!=h:errors.append({'path':rel,'expected':h,'actual':sha(p)})
 releases.append({'directory':folder.name,'version':m.get('version'),'schema_field':key,'entries':len(rows),'errors':errors,'status':'PASS' if not errors else 'STOP_INTEGRITY_FAILURE'})
installs=[];blob=(OUT/'DRIVE_WORKBENCH_INSTALL.md').read_bytes()
for p in sorted(F.glob('*/docs/WORKBENCH_INSTALL.md')):
 pin(p);installs.append({'path':str(p.relative_to(R)),'sha256':sha(p),'byte_identical_to_drive':p.read_bytes()==blob})
target=F/'Euler3D_FreeSpace_Simulator_v0.2.5'
for rel in ['project.json','free_euler/provenance.py','free_euler/provider_bridge.py','docs/FRAMEWORK_CONTRACT.md','docs/SOURCE_CANON_SHA256.txt','VALIDATION_v0.2.5.md','run_all.cmd']:
 pin(target/rel)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
checks=[]
for cmd in ['verify_source.py','framework_preflight.py']:
 p=G/cmd;pin(p)
 run=subprocess.run(['py','-3.14','-B',cmd],cwd=G,env=env,capture_output=True,text=True,timeout=120)
 checks.append({'command':['py','-3.14','-B',cmd],'cwd':str(G),'exit_code':run.returncode,'stdout':run.stdout,'stderr':run.stderr})
index=read(R/'10_docs/registry/catalog_index.json')
registered=index['by_domain']['05_apps']
freeze=read(G/'FRAMEWORK_CANONICAL_FREEZE.json')
missing_original=not list(F.rglob('05_006_Euler3D_Patch_v0.1.0.zip'))
result={'schema':'SST-STANDALONE-INTEGRATION-AUDIT-1','created_utc':datetime.now(timezone.utc).isoformat(),'decision':'NO_GO_REGISTERED_IMPORT',
'recommended_family':str(F.relative_to(R)),'catalog_id':None,'family_yaml_exists':(F/'FAMILY.yaml').exists(),'registered_app_ids':list(registered),
'releases':releases,'drive_source':{'file_id':'1C535EzObRas4ghKXiSpkxkJ-TYlqLtLP','modified_utc':'2026-11-07T07:23:59.766Z','bytes':len(blob),'sha256':hashlib.sha256(blob).hexdigest(),'admission':'user-authorized','publisher_authentication':'NOT_ESTABLISHED'},'install_documents':installs,
'legacy':{'files_snapshotted':len(legacy),'baseline':'PRESERVATION_BASELINE.json','original_v010_zip_found_in_family':not missing_original,'expected_v010_zip_sha256':'c9799eae95ed32941a02e209f821ef64506ba722b3e52460b4c767ebc83795ed','identity_status':'UNVERIFIED_ORIGINAL_ARCHIVE_NOT_LOCATED','zip_metadata_only':zipmeta,'scope':'Legacy bytes preserved during this audit; no proof of original v0.1.0 archive authenticity.'},
'provider':{'generator_version':'v0.4.0','generator_source_files':len(read(G/'SOURCE_FILE_MANIFEST.json')['entries']),'canonical_framework_version':freeze['version'],'embedded_runtime_files':freeze['source_files_verified'],'both_environment_variables_root':str(G),'embedded_runtime_root':str(G/'_sst_runtime'),'checks':checks,'api_execution':'NOT_EXECUTED','limitation':'Current P1C archived adapter only accepts torch_xpu FP32 A075 Ruban evidence, not CUDA or free-space full-field equivalence.'},
'validation':{'python_fp64_solver':'NOT_RUN_THIS_AUDIT','intel_arc_xpu':'NOT_RUN_THIS_AUDIT','nvidia_cuda':'NOT_RUN_THIS_AUDIT','ring_science':'UNRESOLVED','ruban_science':'UNRESOLVED','scientific_status_promoted':False,'version_modified':False,'registry_modified':False},
'metadata_conflicts':[{'field':'test_count','project_json':61,'VALIDATION_v0.2.5.md':62,'action':'Fresh version-bound test receipt before import; no new test success claimed.'}],
'audit_diagnostic':'Initial audit harness expected entries in all release manifests; older two use source_files_sha256. Corrected harness supports both without changing manifests.'}
write('AUDIT.json',result)
write('INPUT_HASHES.json',pins)
write('PRESERVATION_BASELINE.json',{k:pins[k] for k in legacy})
print(json.dumps({'out':str(OUT),'release_checks':releases,'legacy_files':len(legacy),'drive_matches':all(x['byte_identical_to_drive'] for x in installs),'provider_checks':[{k:v[k] for k in ['command','exit_code']} for v in checks],'pins':len(pins)},indent=2))

