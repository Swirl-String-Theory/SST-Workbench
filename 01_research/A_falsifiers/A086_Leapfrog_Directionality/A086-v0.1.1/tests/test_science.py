import sys,unittest,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.spectral import Euler,circle,tube_omega,reflection,seed_fields,local_rk4

class PhysicsTests(unittest.TestCase):
 def setUp(self):self.e=Euler(16,7.)
 def test_mirror_is_involution(self):
  rng=np.random.default_rng(16);u=rng.normal(size=(16,16,16,3))
  self.assertTrue(np.array_equal(reflection(reflection(u)),u))
 def test_projection_divergence(self):
  w=np.random.default_rng(23).normal(size=(16,16,16,3))
  h=self.e.project(self.e.fft(w))
  self.assertLess(self.e.diag(h)['div_l2'],1.e-12)
 def test_opposite_twist_is_physical(self):
  X=circle(1.,0.,128);wm,_=tube_omega(self.e,X,1.,.38,-1)
  wp,_=tube_omega(self.e,X,1.,.38,1)
  w0,_=tube_omega(self.e,X,1.,.38,0)
  self.assertGreater(np.linalg.norm(wm-wp),1.e-6)
  self.assertLess(np.linalg.norm((wp+wm)/2-w0),1.e-10)
 def test_time_reverse_small(self):
  h,X,meta=seed_fields(self.e,'unknot','A',.38,0)
  x=X[::8];h1,x1=local_rk4(self.e,h,x,.004)
  h2,x2=local_rk4(self.e,-h1,x1,.004)
  self.assertLess(np.linalg.norm(self.e.ifft(h2)+self.e.ifft(h)),1.e-7)
  self.assertLess(np.linalg.norm(x2-x),1.e-7)
 def test_trefoil_pitch_changes_helicity(self):
  h0,_,_=seed_fields(self.e,'trefoil','A',.38,0)
  h1,_,_=seed_fields(self.e,'trefoil','A',.38,1)
  self.assertGreater(abs(self.e.diag(h0)['helicity']-self.e.diag(h1)['helicity']),1.e-5)

if __name__=='__main__':unittest.main()
