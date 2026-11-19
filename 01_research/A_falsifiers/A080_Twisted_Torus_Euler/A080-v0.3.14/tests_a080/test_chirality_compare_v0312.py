"""Full-output parity archive comparator: matched n->-n, no false science PASS."""
import hashlib,json,zipfile
from pathlib import Path
import pytest
from compare_chirality_runs import compare

def make(root,chirality,sign=1,delta=0.):
    root.mkdir()
    cfg={'N':16,'box':5.,'core':.25,'p':2,'q':3,'b':.154,
         'samples':256,'epsilon':1e-4,'t_end':.035,'dt_max':.0035,'cfl':.12,
         'perturbation_mode':'k1','chirality':chirality}
    rows=[]
    for n in (0,2):
        n*=sign
        d=[.0001,.0001001,.0001002]
        if n!=0:d[-1]+=delta
        rows.append({'n':n,'times':[0,.01,.02],'distance':d,
           'fit':{'sigma':.004 if n==0 else .005},'delta_sigma':0 if n==0 else .001,
           'invariants_initial':{'helicity':(-1 if chirality=='mirror' else 1)*(2+n*sign)}})
    exe={'executed':True,'results':rows,'provider':'intel','precision':'dd32',
         'actual_backend':'native_cpp_sycl_dd32_research'}
    source={'CAMPAIGN_CONFIG.json':cfg,'GPU_EXECUTION.json':exe}
    files=[]
    for name,obj in source.items():
        raw=(json.dumps(obj,sort_keys=True,indent=2)+'\n').encode()
        (root/name).write_bytes(raw)
        files.append({'path':name,'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
    (root/'OUTPUT_MANIFEST.json').write_text(json.dumps({'files':files})+'\n')
    z=Path(str(root)+'.zip')
    with zipfile.ZipFile(z,'w') as f:
        for p in root.glob('*.json'):f.write(p,p.name)
    Path(str(z)+'.sha256').write_text(hashlib.sha256(z.read_bytes()).hexdigest()+'  '+z.name+'\n')
    return z

def test_mirror_parity_correct(tmp_path):
    o=make(tmp_path/'o','original',sign=1)
    m=make(tmp_path/'m','mirror',sign=-1)
    r=compare(o,m)
    assert r['status']=='PASS_MIRROR_PARITY_DIAGNOSTIC_ONLY'
    assert r['physics_certified'] is False
    assert [a['mirror_n'] for a in r['rows']]==[0,-2]

def test_mirror_mismatch_fails_without_inverting_delta_sigma(tmp_path):
    o=make(tmp_path/'o','original',sign=1)
    m=make(tmp_path/'m','mirror',sign=-1,delta=1e-5)
    r=compare(o,m,distance_rtol=1e-7)
    assert r['status']=='FAIL_MIRROR_PARITY'
    assert r['rows'][1]['status']=='FAIL_PARITY'

def test_zip_checksum_fail_closed(tmp_path):
    o=make(tmp_path/'o','original',sign=1)
    m=make(tmp_path/'m','mirror',sign=-1)
    Path(str(m)+'.sha256').write_text('0'*64+'  bogus.zip\n')
    with pytest.raises(ValueError,match='ZIP_SHA256_MISMATCH'):compare(o,m)

def test_unmatched_inputs_fail_closed(tmp_path):
    o=make(tmp_path/'o','original',sign=1)
    m=make(tmp_path/'m','original',sign=-1)
    with pytest.raises(ValueError,match='CHIRALITY_LABELS'):compare(o,m)
