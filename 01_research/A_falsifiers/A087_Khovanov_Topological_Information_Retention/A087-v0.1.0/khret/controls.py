from .khovanov import braid,compute,linking_braid
from .projection import analyze_curves
import numpy as np

CASES={'unknot':(1,[]),'unlink2':(2,[]),'unlink3':(3,[]),'hopf':(2,[1,1]),'solomon':(2,[1]*4),'trefoil':(2,[1]*3),'mirror_trefoil':(2,[-1]*3),'figure8':(3,[1,-2]*2),'borromean':(3,[1,-2]*3)}
EXPECTED={'unknot':{'0,-1':1,'0,1':1},'unlink2':{'0,-2':1,'0,0':2,'0,2':1},'trefoil':{'0,1':1,'0,3':1,'2,5':1,'2,7':1,'3,7':1,'3,9':1}}
def gate(id,question,status,reason): return {'id':id,'question':question,'status':status,'justification':reason,'evidence_refs':['results'] if status in ('PASS','FAIL','UNRESOLVED','SCREENING') else []}
def run():
    out={}
    for name,(n,w) in CASES.items():
        c,lk=linking_braid(n,w);out[name]={'braid_strands':n,'braid_word':w,'components':c,'linking':lk,**compute(braid(n,w))}
    g0=all(out[k]['kh']==v for k,v in EXPECTED.items()) and all(o['d2_zero'] for o in out.values())
    moves=[('R1+',1,[],2,[1]),('R1-',1,[],2,[-1]),('R2',2,[1]*3,2,[1]*4+[-1]),('R3',3,[1,2,1],3,[2,1,2]),('R3-negative',3,[-1,-2,-1],3,[-2,-1,-2]),('Markov+',2,[1]*3,3,[1]*3+[2]),('Markov-',2,[1]*3,3,[1]*3+[-2])]
    mr={name:compute(braid(n,w))['kh']==compute(braid(m,v))['kh'] for name,n,w,m,v in moves}
    t=np.arange(128)*2*np.pi/128+.031
    p=np.stack([(2+np.cos(3*t))*np.cos(2*t),(2+np.cos(3*t))*np.sin(2*t),np.sin(3*t)],axis=1)
    projection=analyze_curves([p]); pg=projection['status']=='PASS' and projection['kh']==out['trefoil']['kh']
    a,b=out['borromean'],out['unlink3']; deg=a['components']==b['components'] and a['linking']==b['linking'] and a['kh']!=b['kh']
    # Orientation reversal is not the same operation as changing chirality.
    mirror={f'{-int(i)},{-int(j)}':v for k,v in out['trefoil']['kh'].items() for i,j in [k.split(',')]}
    mirror_ok=mirror==out['mirror_trefoil']['kh']
    gates=[gate('G0','Exact F2 homology and d squared zero','PASS' if g0 else 'FAIL','Public calibration diagrams; not a blind physics result.'),gate('G1','Reidemeister and Markov controls, polygon projection','PASS' if all(mr.values()) and pg else 'FAIL','Positive/negative stabilization, R2/R3 and three fixed projections of analytic trefoil.'),gate('G2','Euler sampled retention','BLOCKED','Requires source-verified CPU and XPU trajectory files.'),gate('G3','Degeneracy of linking and zero-framing thin-tube helicity','PASS' if deg else 'FAIL','Borromean and three unlinked components have equal linking and different Kh; zero self-linking is assumed, not measured.'),gate('G4','Framing and twist separation','UNRESOLVED' if mirror_ok else 'FAIL','Mirror grading checked. Ordinary Kh is unframed; material ribbon/framing dynamics not implemented.'),gate('G5','Periodic worldsheets','BLOCKED','No certified periodic orbit or surface invariant.'),gate('G6','Derived holonomy','BLOCKED','No independently derived connection.'),gate('G7','Blind predictive value beyond classical invariants','BLOCKED','No independent held-out dynamical cohort.'),gate('G8','Independent CPU/XPU Euler parity','BLOCKED','No matched-resolution executed backends.')]
    return {'cases':out,'moves':mr,'analytic_projection':projection,'mirror_grading_control':mirror_ok,'gates':gates,'scientific_status':'DEVELOPMENT','blind_status':'PUBLIC_CONTROLS_NOT_BLIND'}
