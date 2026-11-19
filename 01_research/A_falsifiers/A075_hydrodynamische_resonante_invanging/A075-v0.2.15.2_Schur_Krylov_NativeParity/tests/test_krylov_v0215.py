import json
from pathlib import Path
import numpy as np
from ruban_equilibrium.core import torus,GAMMA
from ruban_equilibrium.free_gauge_nk import GaugeSlice
from ruban_equilibrium.diagnose_krylov_v0215 import (
    gauge_rank,checked_jvp,projected_singulars,preconditioner,analytic)

def test_two_gauge_directions_independent():
 g=GaugeSlice.from_reference(torus(0.154,n=48));z=gauge_rank(g)
 assert z['phase_orthobasis_rank']==2
 assert z['phase_orthonormality_error']<1e-12
 assert min(z['phase_operator_singular_values'])>0

def test_both_speed_parameter_jv_against_central_fd():
 g=GaugeSlice.from_reference(torus(0.154,n=48));y=g.y0(3.8,9.8)
 for j in (-2,-1):
  d=np.zeros(len(y));d[j]=1.
  z=checked_jvp(g,y,d)
  assert max(v['central_fd_rel_jvp_error'] for v in z)<2e-4

def test_shape_direction_jvp_against_central_fd():
 g=GaugeSlice.from_reference(torus(0.154,n=48));y=g.y0(3.8,9.8)
 rng=np.random.default_rng(17);d=rng.normal(size=len(y));d/=np.linalg.norm(d)
 z=checked_jvp(g,y,d)
 assert z[-1]['central_fd_rel_jvp_error']<8e-5

def test_restricted_spectrum_does_not_claim_global():
 g=GaugeSlice.from_reference(torus(0.154,n=48));y=g.y0(3.8,9.8)
 z=projected_singulars(g,y,k=6)
 assert len(z['restricted_singular_values_JQ'])==6
 assert all(v>=0 for v in z['restricted_singular_values_JQ'])
 assert 'NOT FULL JACOBIAN' in z['scope']

def test_preconditioner_is_right_transform_and_finite():
 g=GaugeSlice.from_reference(torus(0.154,n=48))
 P=preconditioner(g.n)
 v=np.arange(2*g.n+2,dtype=float)/100
 assert np.all(np.isfinite(P(v))) and P(v).shape==v.shape
 assert np.allclose(P(v)[-2:],v[-2:])

def test_A007_and_parent_input_hash_pinned():
 from ruban_equilibrium.diagnose_krylov_v0215 import starting_point
 g,y,meta=starting_point(1280)
 assert len(y)==2*1280+2
 assert meta['geometry_parity_max_abs']<2e-11
 assert len(meta['sha256'])==64

def test_framework_RC2_metadata_reference_not_frozen():
 data=json.loads((Path(__file__).resolve().parents[1]/'framework_integration'/'FRAMEWORK_v1.1.2_RC2_RELEASE_INFO_REFERENCE.json').read_text())
 assert data['version']=='1.1.2'
 assert data['canonical_frozen'] is False
 assert data['minimum_science_backend_categories']==2
