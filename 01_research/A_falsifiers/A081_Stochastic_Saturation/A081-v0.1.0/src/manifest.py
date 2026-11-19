"""Deterministic provenance manifest for this standalone falsifier pilot."""
from pathlib import Path
import hashlib, json
root=Path(__file__).resolve().parents[1]
out=root/'SST_Stochastic_Saturation_v0.1.0-outputs'
files=[]
for p in sorted(list((root/'src').rglob('*.py'))+list((root/'tests').rglob('*.py'))+
                [root/'README.md',root/'requirements.txt',root/'run_all.cmd',root/'run_all.sh']):
    if p.is_file():
        files.append({'file':str(p.relative_to(root)).replace('\\','/'),
                      'sha256':hashlib.sha256(p.read_bytes()).hexdigest(), 'bytes':p.stat().st_size})
(out/'source_manifest.json').write_text(json.dumps({'files':files,'reference_paper':{
  'title': 'It takes two to tribo: Stochastic charge evolution in repeated binary collisions of acoustically levitated particles',
  'doi':'10.1103/p9zp-hf26', 'used_relation':'Q(t)=Q_sat*(1-exp(-(t-t0)/tau))'
}},indent=2)+'\n',encoding='utf-8')
