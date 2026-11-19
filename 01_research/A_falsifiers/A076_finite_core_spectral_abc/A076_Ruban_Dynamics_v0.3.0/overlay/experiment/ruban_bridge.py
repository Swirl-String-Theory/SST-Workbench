"""Ruban 2018 T(2,3) *model-specific* pilot and ring-cell compatibility audit.

Scientific separation:
  B0 = r0/R0 = 77/500 is Ruban's historical geometry value.
  q_ring = log(L/a) is the *distinct* periodic-cell-to-regulator ratio.
  Lambda = log(R0/xi) is the effective physical core log scale.
The analytic curve is not a verified dynamically relaxed PKLSA seed.
NO Euler closure or independent continuum stability claim is inferred.
"""
from __future__ import annotations
import hashlib, json, math
from pathlib import Path
import numpy as np

RUBAN_B0 = 77 / 500
RUBAN_LAMBDA = 1.4 + 0.5 * math.log(200.0)
RUBAN_DELTA = 1 / 20
RUBAN_GAMMA = 2 * math.pi


def sha_array(x):
    return hashlib.sha256(np.asarray(x, dtype='<f8', order='C').tobytes()).hexdigest()


def trefoil(n: int, b0: float=RUBAN_B0):
    """Closed T(2,3) centerline on a torus of major radius 1.

    B0 is a *seed parameter*, not a core radius or wavelength.
    The phase convention has no effect on the quoted torus dimensions.
    """
    if n<32 or not (0 < b0 < 0.5): raise ValueError('bad n or B0')
    th = 2*math.pi*np.arange(n, dtype=np.float64)/n
    r = 1+b0*np.cos(3*th)
    return np.column_stack((r*np.cos(2*th),r*np.sin(2*th),b0*np.sin(3*th)))


def compatibility(q: float, b0=RUBAN_B0, a=RUBAN_DELTA):
    """Sufficient *bounding-envelope* separation, not intersection test.

    A circle of radius R0+r0 encloses the torus centerline; if adjacent
    periodic copies have center separation > 2*(R0+r0), their enclosing
    spheres cannot overlap. Failure is NOT proof of centerline intersection.
    """
    L=math.exp(q)*a
    diameter=2*(1+b0)
    return dict(q_ring=float(q), core_used=float(a), cell_over_R0=float(L),
                conservative_envelope_diameter_over_R0=diameter,
                min_q_for_nonoverlap_sufficient=float(math.log(diameter/a)),
                bounding_envelope_separation_certified=bool(L>diameter),
                actual_filament_intersection='NOT_TESTED',
                interpretive_scope='geometric sufficient bound only; no physical scale identity')


def curvature_binormal(p):
    # Centered derivatives w.r.t the uniform parametrizing angle (not arc length).
    h=2*math.pi/len(p)
    d1=(np.roll(p,-1,axis=0)-np.roll(p,1,axis=0))/(2*h)
    d2=(np.roll(p,-1,axis=0)-2*p+np.roll(p,1,axis=0))/h**2
    speed=np.linalg.norm(d1,axis=1)
    if min(speed)<1e-12: raise ValueError('degenerate geometric derivative')
    return np.cross(d1,d2)/speed[:,None]**3


def ruban_velocity(p, delta=RUBAN_DELTA, lam=RUBAN_LAMBDA,
                   gamma=RUBAN_GAMMA, batch=64):
    """Midpoint discretization of Ruban regularized Biot-Savart + local induction.

    X_t = Gamma/(4pi) integral (dX' x (X-X'))/(|X-X'|^2+delta^2)^(3/2)
        + Gamma/(4pi)*[Lambda-log(1/delta)]*kappa*b ; R0=1.
    This is a *specified filament closure*, not direct 3-D Euler evolution.
    """
    p=np.asarray(p,dtype=np.float64)
    n=len(p); nxt=np.roll(p,-1,axis=0);dl=nxt-p;mid=(nxt+p)*.5
    vel=np.empty_like(p)
    for i in range(0,n,batch):
        d=p[i:i+batch,None,:]-mid[None,:,:]
        den=(np.sum(d*d,axis=-1)+delta**2)**1.5
        vel[i:i+batch]=(np.cross(dl[None,:,:],d)/den[:,:,None]).sum(axis=1)
    ltilde=lam-math.log(1/delta)
    return gamma/(4*math.pi)*(vel+ltilde*curvature_binormal(p))


def rigid_fit(p,vel):
    """Least-squares best translation and rotation; gauge-clean normal residual."""
    x=p-p.mean(axis=0)
    n=len(x)
    m=np.zeros((n,3,6),dtype=float);m[:,:,:3]=np.eye(3)
    # cross(omega,x) = -[x]_cross omega
    m[:,0,4]=x[:,2];m[:,0,5]=-x[:,1]
    m[:,1,3]=-x[:,2];m[:,1,5]=x[:,0]
    m[:,2,3]=x[:,1];m[:,2,4]=-x[:,0]
    coef=np.linalg.lstsq(m.reshape((-1,6)),vel.reshape(-1),rcond=None)[0]
    fit=(m.reshape((-1,6))@coef).reshape((-1,3))
    tangent=np.roll(p,-1,axis=0)-np.roll(p,1,axis=0)
    tangent=tangent/np.linalg.norm(tangent,axis=1)[:,None]
    residual_vec=vel-fit
    normal=residual_vec-np.sum(residual_vec*tangent,axis=1)[:,None]*tangent
    return dict(rigid_relative_residual=float(np.linalg.norm(residual_vec)/max(np.linalg.norm(vel),1e-30)),
                normal_relative_residual=float(np.linalg.norm(normal)/max(np.linalg.norm(vel),1e-30)),
                translation=coef[:3].tolist(),angular_rate=coef[3:].tolist())


def rhs(p):return ruban_velocity(p)


def heun(p,dt):
    v=rhs(p);pred=p+dt*v
    return p+.5*dt*(v+rhs(pred))


def evolve(p,dt,t_final=.01):
    n=round(t_final/dt)
    if n<1 or abs(n*dt-t_final)>1e-12:raise ValueError('inconsistent final time')
    x=p.copy()
    for _ in range(n):x=heun(x,dt)
    return x


def scan_seed(*, n=96, b_values=None, temporal=False):
    """Registered short-horizon diagnostic. Only the published 0.154 is an anchor;
    nearby B values are deliberately controls, NOT claimed blind discoveries.
    """
    if b_values is None: b_values=[.13,.14,.15,RUBAN_B0,.16,.17,.18]
    results=[]
    for b in b_values:
        p=trefoil(n,b)
        u=ruban_velocity(p)
        fit=rigid_fit(p,u)
        row={'B0':float(b),'n':n,'seed_sha256':sha_array(p),**fit,
             'velocity_norm':float(np.linalg.norm(u)),
             'closure':'Ruban 2018 regularized Biot-Savart + local induction; discrete midpoint',
             'dynamic_stability':'NOT_CERTIFIED'}
        if temporal:
            dt1=.0025;dt2=.00125;T=.01
            x1=evolve(p,dt1,T);x2=evolve(p,dt2,T)
            row['time_step_diagnostic']={'T':T,'dt1':dt1,'dt2':dt2,
                 'relative_error':float(np.linalg.norm(x1-x2)/max(np.linalg.norm(x2),1e-30)),
                 'qualification':'two-step consistency only; no spatial/long-time convergence'}
        results.append(row)
        print(f'[RUBAN] B0={b:.6f} N={n} normal_resid={fit["normal_relative_residual"]:.6g}',flush=True)
    return {'schema':'A076-RUBAN-Q-bridge-1',
            'published_reference':{'B0':RUBAN_B0,'Lambda':RUBAN_LAMBDA,'delta_R0':RUBAN_DELTA,
                  'Gamma_Ruban_units':RUBAN_GAMMA,'xi_R0':math.exp(-RUBAN_LAMBDA),
                  'local_induction_coefficient':RUBAN_LAMBDA-math.log(1/RUBAN_DELTA)},
            'geometry_status':'ANALYTIC_RUBAN_SEED_NOT_E010_EXPORT',
            'model_status':'SHORT_TIME_FILAMENT_DIAGNOSTIC_NOT_EULER_STABILITY',
            'scan':results,
            'periodic_bridge':[compatibility(q,RUBAN_B0,a) for a in (RUBAN_DELTA,math.exp(-RUBAN_LAMBDA))
                                for q in (2.51,2.52,2.53)],
            'interpretation':'B0, Lambda and q_ring independent; failed bounding envelope test blocks direct periodic correspondence'}


def run_ruban_stage(root,out,mode):
    dest=Path(out)/'abc_science';dest.mkdir(parents=True,exist_ok=True)
    full=str(mode).upper() in ('FULL','CERTIFY')
    payload=scan_seed(n=128 if full else 64,temporal=full)
    (dest/'RUBAN_BRIDGE.json').write_text(json.dumps(payload,indent=2,allow_nan=False)+'\n',encoding='utf8')
    return payload
