"""Free normal-graph Newton--Krylov for the *actual GL4* Ruban operator.

The frozen A007 baseline, gamma, regularizer and model are unchanged.
Each N is freshly solved in its own 2N+2 dimension. The initial guess may
come from the preceding N, but accepted equilibria are NEVER inferred by
re-evaluating a single coarse-grid root.
"""
from __future__ import annotations
import numpy as np
from scipy.sparse.linalg import LinearOperator,gmres
from .core import DELTA,GAMMA
from .free_gauge_nk import GaugeSlice,InvalidCurve,eval_system
from .gauss_fast import field_gauss_fast
from .gauss_jvp import evaluate_and_jvp


def solve_gl(reference, *, initial=None, delta=DELTA, max_newton=12,
             restart=30, cycles=3, krylov_rtol=.02, target=1e-8,
             smooth_strength=.008, max_chart=.55, verbose=False):
 g=GaugeSlice.from_reference(reference)
 y=g.y0() if initial is None else np.array(initial,float,copy=True)
 if y.shape!=(2*g.n+2,):raise ValueError('initial must hold 2N+2 scalars')
 if np.any(~np.isfinite(y)):raise ValueError('nonfinite initial')
 w=np.fft.fftfreq(g.n,d=1/g.n)
 sm=1/(1+smooth_strength*w*w)
 def pre(z):
  # Pseudodifferential approximation to the inverse binormal induction: 
  # Fourier smoothing followed by a 90-degree normal-plane rotation.
  # This changes only the Krylov search coordinates, NOT Ruban's equation.
  xyz=np.fft.ifft(np.fft.fft(z[:-2].reshape(g.n,2),axis=0)*sm[:,None],axis=0).real
  xyz=np.stack((-xyz[:,1],xyz[:,0]),axis=1)
  return np.r_[xyz.ravel(),z[-2:]]
 def residual(yy):
  f,m=eval_system(g,yy,delta=delta,max_displacement=max_chart,
     velocity_function=lambda xx:field_gauss_fast(xx,delta=delta,order=4))
  return f,m
 rows=[];status='MAX_NEWTON'
 for k in range(max_newton+1):
  try: f,meta=residual(y)
  except (InvalidCurve,ValueError,FloatingPointError) as exc:
   status='INVALID_CHART';rows.append({'iteration':k,'error':str(exc)});break
  merit=float(np.linalg.norm(f)/np.sqrt(g.n))
  row={'iteration':k,'epsilon':meta['epsilon'],'merit':merit,'gauge_norm':meta['gauge_norm'],
       'U':meta['U'],'Omega':meta['Omega']}
  rows.append(row)
  if verbose:print(f'GL Newton N={g.n} it={k} eps={meta["epsilon"]:.9g}, merit={merit:.9g}',flush=True)
  if meta['epsilon']<=target and meta['gauge_norm']<=target:
   status='FINITE_N_GAUSS_ROOT';break
  if k==max_newton:break
  def mv(z):
   dz=pre(z)
   return evaluate_and_jvp(g,y,dz,delta=delta)[1]
  op=LinearOperator((len(y),len(y)),matvec=mv,dtype=float)
  trace=[]
  try:
   step,info=gmres(op,-f,rtol=krylov_rtol,atol=0.,restart=restart,
     maxiter=cycles,callback=lambda n:trace.append(float(n)),callback_type='pr_norm')
  except (InvalidCurve, ValueError, FloatingPointError) as exc:
   status='INVALID_KRYLOV';row['error']=str(exc);break
  row['krylov_info']=int(info)
  row['krylov_steps']=len(trace)
  row['krylov_terminal']=trace[-1] if trace else None
  direction=pre(step)
  if not np.isfinite(direction).all() or np.linalg.norm(direction)>1e4:
   status='BAD_KRYLOV_STEP';break
  accepted=False
  for j in range(18):
   scale=2.**(-j)
   trial=y+scale*direction
   try:
    ft,mt=residual(trial)
   except (InvalidCurve,ValueError,FloatingPointError):continue
   test=float(np.linalg.norm(ft)/np.sqrt(g.n))
   if test < merit*(1-1e-5*scale):
    y=trial;row['step']=scale;row['merit_next']=test;accepted=True;break
  if not accepted:
   status='LINESEARCH_STALLED';break
 try:fin,meta=residual(y)
 except Exception:
  meta={'epsilon':float('inf'),'gauge_norm':float('inf'),'U':float('nan'),'Omega':float('nan')}
  fin=np.full(len(y),np.nan)
 return {'x':g.coordinates(y),'y':y,'gauge':g,'status':status,'summary':meta,
         'history':rows,'final_merit':float(np.linalg.norm(fin)/np.sqrt(g.n)),
         'scientific_status':'FINITE_N_ONLY_NOT_CONTINUUM_CERTIFIED'}
