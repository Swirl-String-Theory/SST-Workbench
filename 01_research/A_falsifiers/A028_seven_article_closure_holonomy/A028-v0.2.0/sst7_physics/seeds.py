"""Auditable analytic seed constructions, NOT original unpublished Ruban vertices."""
from __future__ import annotations
import hashlib
import json
import numpy as np
from pathlib import Path

B0=77.0/500.0
RUBAN_DELTA=1.0/20.0
LAMBDA=7.0/5.0+np.log(200.0)/2.0
RUBAN_LIA_COEFF=0.5*(LAMBDA+np.log(RUBAN_DELTA))

def ruban_t23(n: int, equal_arclength: bool=True) -> np.ndarray:
    if n<16:raise ValueError('n must be >=16')
    def curve(t):
        r=1+B0*np.cos(3*t)
        return np.stack([r*np.cos(2*t),r*np.sin(2*t),B0*np.sin(3*t)],axis=-1)
    if not equal_arclength:return curve(2*np.pi*np.arange(n)/n)
    dense=max(16384, n*32)
    t=np.linspace(0,2*np.pi,dense+1)
    x=curve(t)
    seg=np.linalg.norm(np.diff(x,axis=0),axis=1)
    s=np.insert(np.cumsum(seg),0,0.)
    tq=np.interp(np.arange(n)*s[-1]/n,s,t)
    return curve(tq)

def ring(n:int=144, radius:float=.07,z:float=0.,center=(0.,0.),chirality:float=1.):
    if n<16 or radius<=0:raise ValueError('bad ring')
    t=2*np.pi*np.arange(n)/n
    return np.column_stack([center[0]+radius*np.cos(t),center[1]+chirality*radius*np.sin(t),np.full(n,z)])

def case_specs(n:int=72):
    """Dict keyed by interpretation; generator never puts labels inside blinded NPZ."""
    r=ruban_t23(n)
    # All configurations share deterministic source geometry. For Ruban controls
    # the individual solver model is explicitly regularized filament plus LIA.
    def fil(pts,gamma,core,lia=0.):return {'x':pts,'gamma':float(gamma),'core':float(core),'lia':float(lia)}
    g=2*np.pi
    base=fil(r,g,RUBAN_DELTA,RUBAN_LIA_COEFF)
    r1=ring(n,.07,-.015);r2=ring(n,.07,+.015)
    # Two independent coaxial unknots; no claim that initial state already leapfrogs.
    out={
       'ruban_isolated':{'parts':[base],'length_unit':'R0=1 (dimensionless)','hypothesis':'reference perturbation growth'},
       'ruban_plus_unknot':{'parts':[base,fil(ring(n,.65,.26),g,RUBAN_DELTA)],'length_unit':'R0=1 (dimensionless)','hypothesis':'one reciprocal background tube'},
       'ruban_plus_two_unknots':{'parts':[base,fil(ring(n,.65,.26),g,RUBAN_DELTA),fil(ring(n,.65,-.26),g,RUBAN_DELTA)],'length_unit':'R0=1 (dimensionless)','hypothesis':'two reciprocal background tubes'},
       'ruban_plus_opposite_unknot':{'parts':[base,fil(ring(n,.65,.26),-g,RUBAN_DELTA)],'length_unit':'R0=1 (dimensionless)','hypothesis':'chirality reversal null'},
       'leapfrog_two_unknots_plus':{'parts':[fil(r1,.002,.0015),fil(r2,.002,.0015)],'length_unit':'SI m/s','hypothesis':'same sign coaxial ring leapfrog candidate'},
       'leapfrog_two_unknots_minus':{'parts':[fil(r1,.002,.0015),fil(r2,-.002,.0015)],'length_unit':'SI m/s','hypothesis':'opposite circulation null'},
       'leapfrog_far_separation_null':{'parts':[fil(ring(n,.07,-.10),.002,.0015),fil(ring(n,.07,.10),.002,.0015)],'length_unit':'SI m/s','hypothesis':'far separated interaction null'},
    }
    return out

def sha(b:bytes):return hashlib.sha256(b).hexdigest()

def seed_report(n:int):
    a=ruban_t23(n)
    seg=np.linalg.norm(np.roll(a,-1,axis=0)-a,axis=1)
    return {'b0_exact':'77/500','b0_float':B0,'delta_exact':'1/20','delta_float':RUBAN_DELTA,
            'Ruban_lambda':float(LAMBDA),'Ruban_local_induction_coefficient':float(RUBAN_LIA_COEFF),
            'analytic_reconstruction_not_original_paper_vertices':True,'equal_arclength_coeff_var':float(np.std(seg)/np.mean(seg)),
            'geometry_sha256':sha(a.astype('<f8').tobytes())}

def write_seeds(directory:Path,n:int):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    for name,spec in case_specs(n).items():
        x=np.concatenate([p['x'] for p in spec['parts']],axis=0)
        offsets=np.cumsum([0]+[len(p['x']) for p in spec['parts']])
        payload={'points':x,'offsets':np.asarray(offsets,dtype=np.int32),
                 'gamma':np.asarray([p['gamma'] for p in spec['parts']]),
                 'core':np.asarray([p['core'] for p in spec['parts']]),
                 'lia':np.asarray([p['lia'] for p in spec['parts']])}
        np.savez_compressed(directory/(name+'.npz'),**payload)
        (directory/(name+'.json')).write_text(json.dumps({'name':name,'units':spec['length_unit'],'hypothesis':spec['hypothesis'],
          'source_class':'ANALYTIC_TEST_SEED','components':len(spec['parts']),
          'npz_sha256':sha((directory/(name+'.npz')).read_bytes())},indent=2)+'\n')
    (directory/'RUBAN_ANALYTIC_PROVENANCE.json').write_text(json.dumps(seed_report(n),indent=2)+'\n')
