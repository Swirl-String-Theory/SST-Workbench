#!/usr/bin/env python3
"""Check all stage receipts and A999 independent acceptance JSON before PASS."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime,timezone
STAGES=('01_CUDA_ENV','02_CUDA_TESTS','03_CUDA_FP64','04_CUDA_DD32','05_INTEL_ENV','06_INTEL_TESTS','07_INTEL_DD32')
A999={'03_CUDA_FP64':('cuda','float64'),'04_CUDA_DD32':('cuda','dd32'),'07_INTEL_DD32':('intel','dd32')}

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def summary(folder, expected=STAGES):
    folder=Path(folder).resolve();results=[];errors=[]
    for name in expected:
        receipt=folder/(name+'.receipt.json')
        if not receipt.exists():
            results.append({'stage':name,'status':'NOT_RUN'})
            errors.append(name+': no stage receipt')
            continue
        try:
            d=json.loads(receipt.read_text(encoding='utf-8'))
            p=Path(d['log_file'])
            if not p.is_file() or sha(p)!=d['log_sha256']:
                raise ValueError('stage log SHA mismatch')
            if d['stage']!=name or d['exit_code']!=0 or d['status']!='PASS':
                errors.append(name+': stage did not PASS')
            if name in A999 and d['status']=='PASS':
                content=p.read_text(encoding='utf-8',errors='replace')
                found=re.findall(r'\[PRECISION\] Acceptance:\s*(.+?\.acceptance\.json)\s*$',content,re.M)
                if len(found)!=1:raise ValueError('Expected one independent A999 receipt path, got '+str(len(found)))
                ar=Path(found[0].strip().strip('"'))
                if not ar.is_file():raise ValueError('A999 acceptance JSON missing')
                audit=json.loads(ar.read_text(encoding='utf-8'))
                if audit.get('status')!='PASS_TECHNICAL_INTEGRATION_ONLY' or audit.get('failures')!=[]:
                    raise ValueError('A999 audit not passed')
                if set(audit.get('executed_backend_categories',[]))!={'py','cpp','gpu'}:
                    raise ValueError('A999 incomplete backend execution')
                if audit.get('numerical_verdict',{}).get('status')!='PASS':
                    raise ValueError('A999 numerical parity not passed')
                if audit.get('physical_certification')!='NOT_EVALUATED':
                    raise ValueError('A999 inadvertently promoted physics')
                config=Path(audit['instance'])/'falsifier.toml'
                import tomllib
                with config.open('rb') as f: conf=tomllib.load(f)
                want_provider,want_precision=A999[name]
                if conf.get('gpu',{}).get('provider')!=want_provider or conf.get('gpu',{}).get('precision')!=want_precision:
                    raise ValueError('A999 frozen provider/precision mismatch')
                d['acceptance_file']=str(ar)
                d['acceptance_sha256']=sha(ar)
                d['numerical_status']=audit['numerical_verdict']['status']
            results.append({'stage':name,'status':d['status'],'exit_code':d['exit_code'],
                            'elapsed_seconds':d.get('elapsed_seconds'),'log_sha256':d['log_sha256'],
                            **({'acceptance_file':d['acceptance_file'],'acceptance_sha256':d['acceptance_sha256']} if 'acceptance_file' in d else {})})
        except Exception as exc:
            results.append({'stage':name,'status':'INVALID_EVIDENCE','error':str(exc)})
            errors.append(name+': '+str(exc))
    return {'schema':'SST-FRAMEWORK-V112-RC2-WINDOWS-ACCEPTANCE-1',
            'version':'1.1.2','candidate':'RC2_GPU_AUTOENV',
            'scope':'TECHNICAL_NUMERICAL_INTEGRATION_ONLY',
            'status':'PASS_TECHNICAL_INTEGRATION_ONLY' if not errors else 'NOT_CERTIFIED',
            'physical_certification':'NOT_EVALUATED','observed_at_utc':datetime.now(timezone.utc).isoformat(),
            'stages':results,'errors':errors}

def main():
    p=argparse.ArgumentParser();p.add_argument('--folder',required=True)
    a=p.parse_args();folder=Path(a.folder);result=summary(folder)
    dest=folder/'WINDOWS_ACCEPTANCE_SUMMARY.json'
    if dest.exists():raise FileExistsError('Refusing to overwrite existing summary: '+str(dest))
    dest.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    print('\n========== RC2 WINDOWS ACCEPTANCE SUMMARY ==========')
    for stage in result['stages']:print('%-21s %-16s' % (stage['stage'],stage['status']))
    print('RESULT:',result['status'],'| physical:',result['physical_certification'])
    print('Evidence:',dest)
    for e in result['errors']:print('BLOCKER:',e)
    return 0 if not result['errors'] else 3
if __name__=='__main__':raise SystemExit(main())
