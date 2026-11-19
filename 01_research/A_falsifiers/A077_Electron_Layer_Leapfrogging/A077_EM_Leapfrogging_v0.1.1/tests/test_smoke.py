import sys, math, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from emlf import Config,init_pair,biot_savart_periodic, em_local_field_tests

class TestPhysicsConventions(unittest.TestCase):
    def test_initial_geometry(self):
        c=Config(n_per_helix=16)
        x=init_pair(c,0)
        self.assertEqual(x.shape,(2,16,3))
        np.testing.assert_allclose(np.hypot(x[:,:,0],x[:,:,1]),c.R,atol=1e-14)
        np.testing.assert_allclose(x[0,:,:2],-x[1,:,:2],atol=1e-14)
    def test_kernel_finite(self):
        c=Config(n_per_helix=16)
        v=biot_savart_periodic(init_pair(c,0.),c)
        self.assertTrue(np.isfinite(v).all())
    def test_em_mapping_no_net_charge(self):
        d=em_local_field_tests()
        self.assertLess(abs(d['net_charge_periodic']),1e-10)
        self.assertGreater(d['local_charge_L2'],0)
    def test_em_mapping_faraday_steady(self):
        d=em_local_field_tests()
        self.assertLess(d['steady_faraday_curlE_max'],1e-10)
    def test_phase_offset(self):
        c=Config(n_per_helix=32)
        z=init_pair(c,1/40.)
        p0=np.angle(z[0,0,0]+1j*z[0,0,1])
        p1=np.angle(z[1,0,0]+1j*z[1,0,1])
        dp=np.angle(np.exp(1j*(p1-p0)))
        self.assertAlmostEqual(dp,math.pi-2*math.pi/40,places=12)

if __name__=='__main__':unittest.main()
