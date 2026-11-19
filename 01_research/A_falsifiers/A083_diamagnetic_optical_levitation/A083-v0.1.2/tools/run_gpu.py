"""Optional independent GPU execution, never CPU fallback. Must be run on target GPU."""
import argparse,hashlib,json,sys,datetime
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from experiment.magnetostatics import config_objects,field_numpy
from experiment.magnet_gpu import field_gpu

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
if __name__=='__main__':
  a=argparse.ArgumentParser();a.add_argument('--provider',choices=('cuda','xpu'),default='cuda');a.add_argument('--output',default=None);args=a.parse_args()
  cfg_path=ROOT/'configs'/'baseline.json';c=json.loads(cfg_path.read_text());m,_=config_objects(c)
  pts=np.array([[.001,-.00045,.0007],[.0002,.0005,.0014],[-.00075,.0007,.0009],[.001,.001,.002]],dtype=float)
  try:
      gpu,device=field_gpu(pts,m,order=16,provider=args.provider)
      cpu=field_numpy(pts,m,16)
      err=float(np.linalg.norm(gpu-cpu)/max(np.linalg.norm(cpu),1e-30))
      out=Path(args.output) if args.output else ROOT.parent/'A083-v0.1.2-outputs'/'gpu'
      out.mkdir(parents=True,exist_ok=True)
      payload={'schema':'A083-INDEPENDENT-GPU-1','provider':args.provider,'actual_device':device,'executed':True,'precision':'native-fp64' if args.provider=='cuda' else 'NOT_IMPLEMENTED',
               'authority':'SCREENING_ONLY','input_sha256':sha(cfg_path),'source_sha256':sha(ROOT/'experiment'/'magnet_gpu.py'),
               'relative_l2':err,'tolerance':c['preregistered_validation']['backend_relative_l2_tolerance'],
               'status':'PASS_NUMERICAL_PARITY_ONLY' if err <= c['preregistered_validation']['backend_relative_l2_tolerance'] else 'FAIL_NUMERICAL_PARITY'}
      (out/'GPU_RESULT.json').write_text(json.dumps(payload,indent=2)+'\n',encoding='utf8')
      print(json.dumps(payload,indent=2));sys.exit(0 if err<=payload['tolerance'] else 2)
  except Exception as ex:
      print(f'GPU_NOT_EXECUTED: {type(ex).__name__}: {ex}',file=sys.stderr)
      sys.exit(3)
