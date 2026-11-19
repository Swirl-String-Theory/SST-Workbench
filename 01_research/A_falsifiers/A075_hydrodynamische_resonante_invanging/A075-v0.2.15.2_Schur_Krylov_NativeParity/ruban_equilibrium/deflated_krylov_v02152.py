"""A075-v0.2.15.2: explicit Fourier coarse-space augmented RIGHT preconditioning.

No claim of a spectral stability result. The only certified linear convergence
metric is the true residual of the original, unpreconditioned Jacobian equation.
"""
from __future__ import annotations
import time
import numpy as np
from scipy.sparse.linalg import LinearOperator, gmres
from .diagnose_krylov_v0215 import analytic, residual, preconditioner


def dominant_frequencies(f, n, count=18):
    """Choose actual residual-bearing harmonics, with invariant low-mode controls."""
    v=np.asarray(f[:-2]).reshape(n,2)
    c=np.fft.rfft(v,axis=0)
    pow=np.sum(abs(c)**2,axis=1)
    chosen=set(range(0,7))
    for k in np.argsort(pow[7:n//2])[-count:]+7:
        chosen.update((int(k)-1,int(k),int(k)+1))
    return sorted(k for k in chosen if 0<=k<n//2)


def build_coarse(g, y, f, *, count=12, svd_cutoff=1e-8, max_columns=112, seed=20261112):
    """Column-orthogonal coarse variables: Fourier normal modes + phase/velocity.

    Map W=J Z is computed from exact analytic JVP; pseudoinverse acts only on
    projected range, while the FFT-based P0 handles its orthogonal complement.
    This is a multiplicative additive-Schur/coarse-space preconditioner, not
    a modification of the underlying Ruban operator.
    """
    n=g.n; theta=np.arange(n)*2*np.pi/n
    freq=dominant_frequencies(f,n,count)
    cols=[]; names=[]
    for k in freq:
        for kind,phi in [('cos',np.cos(k*theta)),('sin',np.sin(k*theta))]:
            if k==0 and kind=='sin':continue
            for c in range(2):
                q=np.zeros((n,2));q[:,c]=phi
                cols.append(np.r_[q.reshape(-1),0.,0.]); names.append(f'k{k}_{kind}_{c}')
    for c in range(2):
        v=np.r_[g.phase_orthobasis[:,c],0.,0.];cols.append(v);names.append(f'gauge_{c}')
    for c in range(2):
        v=np.zeros(2*n+2);v[-2+c]=1.;cols.append(v);names.append(f'speed_{c}')
    # restrict count if budget requests smaller number; preserve speed and phases
    if len(cols)>max_columns:
        front=max_columns-4;cols=cols[:front]+cols[-4:];names=names[:front]+names[-4:]
    Z=np.column_stack(cols)
    Z,R=np.linalg.qr(Z,mode='reduced')
    t0=time.perf_counter()
    W=np.column_stack([analytic(g,y,Z[:,i]) for i in range(Z.shape[1])])
    U,s,Vh=np.linalg.svd(W,full_matrices=False)
    # Rank-diagnostic cutoff is declared before inspecting Newton outcomes.
    keep=s>=s[0]*svd_cutoff
    if not np.any(keep):raise RuntimeError('Coarse model singular')
    Ur=U[:,keep]; invs=1/s[keep];Vr=Vh[keep,:]
    P0=preconditioner(n,rotate=True)
    def P(v):
        v=np.asarray(v,dtype=float)
        c=(Vr.T*(invs))@(Ur.T@v)
        return Z@c + P0(v-W@c)
    met={'selected_frequencies':freq,'coarse_columns':int(Z.shape[1]),
        'numerical_rank':int(np.sum(keep)),'max_singular':float(s[0]),
        'min_retained_singular':float(s[keep][-1]),
        'min_raw_singular':float(s[-1]),'svd_cutoff':svd_cutoff,
        'build_seconds':time.perf_counter()-t0,'invariant_block_names':names[-4:],
        'method':'multiplicative projected coarse correction + FFT right smoother',
        'full_jacobian_singular_values_known':False}
    return P,met


def solve_trial(g,y, *, pre='coarse',restart=80,cycles=3,rtol=.02,
                count=12,max_columns=112, raw_f=None):
    f,_=residual(g,y) if raw_f is None else (raw_f,None)
    begin=time.perf_counter()
    if pre=='coarse':P,metrics=build_coarse(g,y,f,count=count,max_columns=max_columns)
    elif pre=='symbol':P,metrics=build_symbol(g,y,probes=8,max_mode=128)
    elif pre=='old':P=preconditioner(g.n);metrics={'method':'legacy_fft_rotated_smoother'}
    elif pre=='identity':P=lambda z:z;metrics={'method':'identity'}
    else:raise ValueError(pre)
    n=len(y);trace=[]
    def mv(z):return analytic(g,y,P(z))
    A=LinearOperator((n,n),matvec=mv,dtype=float)
    z,info=gmres(A,-f,atol=0.,rtol=rtol,restart=restart,maxiter=cycles,
                 callback=lambda v:trace.append(float(v)),callback_type='pr_norm')
    dy=P(z)
    true=float(np.linalg.norm(analytic(g,y,dy)+f)/max(np.linalg.norm(f),1e-300))
    return {'preconditioner':pre,'gmres_info':int(info),'steps':len(trace),
            'trace':trace,'linear_true_relative_residual':true,
            'linear_stop_met':bool(info==0 and true<=rtol),
            'correction_norm':float(np.linalg.norm(dy)),
            'runtime_seconds':time.perf_counter()-begin,'meta':metrics,'dy':dy}


def build_symbol(g,y, *,probes=10,max_mode=128,seed=17421,cutoff=1e-3):
    """Randomized principal-symbol estimate, no full-J singular-value assertion.

    The same JVP used by Krylov is sampled with deterministic broadband probes.
    Complex 2-by-2 least-squares identifies the frequency-local block; its
    inverse is Tikhonov-filtered. Both real/imaginary parts are preserved.
    This is diagnostic/experimental and is rejected if residuals worsen.
    """
    n=g.n;rng=np.random.default_rng(seed)
    X=np.zeros((probes,n//2+1,2),dtype=np.complex128)
    Y=np.zeros_like(X)
    for i in range(probes):
        z=rng.standard_normal((n,2));z/=np.sqrt(n)
        F=np.r_[z.ravel(),0.,0.]
        jv=analytic(g,y,F)
        X[i]=np.fft.rfft(z,axis=0)
        Y[i]=np.fft.rfft(jv[:-2].reshape(n,2),axis=0)
    inv=np.empty((max_mode+1,2,2),complex)
    sv=[]
    for k in range(max_mode+1):
        a=np.linalg.lstsq(X[:,k,:],Y[:,k,:],rcond=None)[0].T
        U,s,Vh=np.linalg.svd(a)
        threshold=max(s[0]*cutoff,1e-9)
        # Filter singular values using damped Moore-Penrose; no ill-defined inverses.
        si=s/(s*s+threshold*threshold)
        inv[k]=(Vh.conj().T*si)@U.conj().T
        sv.append([float(s[0]),float(s[-1])])
    old=preconditioner(n)
    def P(v):
        tmp=np.fft.rfft(np.asarray(v[:-2]).reshape(n,2),axis=0)
        s=tmp[:max_mode+1].copy()
        tmp[:max_mode+1]=np.einsum('kij,kj->ki',inv,s)
        z=np.fft.irfft(tmp,n=n,axis=0).reshape(-1)
        # Blend with legacy smoother only for unmodeled high frequencies.
        raw=old(v)
        higher=np.fft.rfft(raw[:-2].reshape(n,2),axis=0)
        zz=np.fft.rfft(z.reshape(n,2),axis=0)
        zz[max_mode+1:]=higher[max_mode+1:]
        return np.r_[np.fft.irfft(zz,n=n,axis=0).real.ravel(),v[-2:]]
    return P,{'method':'estimated_complex_fourier_2x2_symbol','probe_count':probes,
              'max_mode':max_mode,'singular_value_pairs':sv,
              'scope':'experimental_pseudodifferential_preconditioner'}
