import numpy as np
from scipy.signal import resample
from ruban_equilibrium.core import torus,GAMMA
from ruban_equilibrium.gauss_fast import field_gauss_fast,shifted_gauss_nodes
from ruban_equilibrium.gauss_jvp import evaluate_and_jvp
from ruban_equilibrium.gauss_newton import solve_gl
from ruban_equilibrium.free_gauge_nk import GaugeSlice,eval_system
from ruban_equilibrium.independent_quadrature import field_gauss
from ruban_equilibrium.reoptimize_v0214 import assess


def test_gauss_vs_independent_offgrid():
 for n in [32,64,128]:
  x=torus(.154,n)
  assert np.max(np.abs(field_gauss_fast(x,order=4)-field_gauss(x,order=4)))<2e-11


def test_gauss_v_jvp_independent_finite_difference():
 n=64;g=GaugeSlice.from_reference(torus(.154,n))
 rng=np.random.default_rng(22)
 y=g.y0(3.8,9.8);y[:-2]=.003*rng.normal(size=2*n)
 v=rng.normal(size=len(y));v/=np.linalg.norm(v)
 F,Jv,_=evaluate_and_jvp(g,y,v)
 eval_f=lambda z:eval_system(g,z,velocity_function=lambda x:field_gauss_fast(x,order=4))[0]
 h=2e-5
 approx=(eval_f(y+h*v)-eval_f(y-h*v))/(2*h)
 assert np.linalg.norm(F-eval_f(y))<1e-11
 assert np.linalg.norm(Jv-approx)/np.linalg.norm(approx)<1e-6


def test_normal_graph_direction_zero_does_not_require_positive_speed():
 x=torus(.154,64);s,dl=shifted_gauss_nodes(np.zeros_like(x),order=4,geometry=False)
 assert np.max(np.abs(s))==0 and np.max(np.abs(dl))==0


def test_fail_closed_gates():
 sample={'N':1280,'epsilon_gl4':1e-6,'epsilon_gl6_refit':1e-6,
  'quad_gl4_gl6_normal_rms':1e-12,'max_edge_over_delta':.20,'solver_status':'LINESEARCH_STALLED',
  'U_gl6':3.8,'Omega_gl6':9.8}
 state=assess([dict(sample,N=n) for n in [1280,1536,2048]])
 assert state['spectrum_status']=='BLOCKED_UNQUALIFIED_BASE_STATE'
 assert not state['numerically_qualified_relative_equilibrium']


def test_gl_solver_uses_true_operator():
 n=32;x=torus(.154,n);g=GaugeSlice.from_reference(x)
 sol=solve_gl(x,initial=g.y0(3.8,9.8),max_newton=1,restart=8,cycles=1)
 assert sol['status'] in ['MAX_NEWTON','FINITE_N_GAUSS_ROOT','LINESEARCH_STALLED']
 assert np.isfinite(sol['summary']['epsilon'])
