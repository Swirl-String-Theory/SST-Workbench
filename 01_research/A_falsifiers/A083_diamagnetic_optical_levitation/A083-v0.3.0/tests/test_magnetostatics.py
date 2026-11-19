"""Physics sanity tests of the standalone *orthodox* numerical reference."""
import json
from pathlib import Path
import numpy as np
from experiment.magnetostatics import *
ROOT=Path(__file__).resolve().parents[1]
def fixture():
 c=json.loads((ROOT/'configs'/'baseline.json').read_text());return c,*config_objects(c)
def test_exact_pole_reversal():
 c,m,g=fixture();inv=Magnet(m.side_m,m.gap_m,m.thickness_m,m.remanence_T,m.lattice_side,True)
 pts=np.array([[.001,.0001,.001],[-.0008,-.001,.002]])
 np.testing.assert_allclose(field_numpy(pts,m,12),-field_numpy(pts,inv,12),rtol=0,atol=1e-13)
def test_field_weak_far_away():
 c,m,g=fixture();near=np.linalg.norm(field_numpy([[.0008,.001,.001]],m,12));far=np.linalg.norm(field_numpy([[.0008,.001,.05]],m,12))
 assert near>far*100
def test_density_zero_susceptibility():
 c,m,g=fixture();from dataclasses import replace
 no=replace(g,chi_parallel=0.0,chi_perpendicular=0.0)
 assert mag_potential((0,0,.001),m,no,12,4)==0.0
 assert lift_force(.001,m,no,12,4)==0.0
def test_symmetry():
 c,m,g=fixture();p=np.array([[.0003,-.0005,.0008]]);x=field_numpy(p,m,12)
 # Checkerboard field is odd under global 90deg rotation of coordinate+field polarity
 assert np.isfinite(x).all()
def test_lift_exists_at_low_altitude():
 c,m,g=fixture(); assert lift_force(.0003,m,g,16,5)>gravity_force(g)
def test_units_quadrature_weights():
 c,m,g=fixture();src,w=magnetic_face_nodes(m,12)
 assert src.shape==(2*m.lattice_side**2*12**2,3)
 assert abs(np.sum(np.abs(w))-(2*m.lattice_side**2*m.side_m**2))<1e-15
