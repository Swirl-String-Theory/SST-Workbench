"""Deterministic engineering regression; not scientific certification."""
import json,tempfile,unittest
from pathlib import Path
import numpy as np
from .seeds import ruban_t23,ring,B0,seed_report,case_specs
from .filament import State,biot_savart,impulse,simulate,leapfrog_screen
from .campaign import prepare,score,reveal,make_archive,hashfile
from .external import compare_euler_outputs
from .fields import differential

class TestPhysicsProduction(unittest.TestCase):
    def test_ruban_parameters_and_geometry(self):
        x=ruban_t23(128)
        self.assertEqual(x.shape,(128,3))
        self.assertAlmostEqual(B0,.154)
        self.assertAlmostEqual(seed_report(128)['Ruban_local_induction_coefficient'],.5267132048600136,places=10)
        rr=np.sqrt(x[:,0]**2+x[:,1]**2)
        self.assertTrue(np.allclose((rr-1)**2+x[:,2]**2,B0**2,rtol=0,atol=1e-12))
        seg=np.linalg.norm(np.roll(x,-1,axis=0)-x,axis=1)
        self.assertLess(np.std(seg)/np.mean(seg),.001)

    def test_biot_savart_axis_and_gamma_reversal(self):
        R=.07;G=.002;a=.0015
        x=ring(256,R,0);s=State([x],np.array([G]),np.array([a]),np.array([0.]))
        v=biot_savart(s,np.array([[0.,0.,0.]]))[0]
        v_expected=G*R*R/(2*(R**2+a*a)**1.5)
        self.assertLess(abs(v[2]/v_expected-1),.001)
        s.gamma*=-1
        np.testing.assert_allclose(biot_savart(s,np.array([[0.,0.,0.]]))[0],-v,rtol=1e-14,atol=1e-16)

    def test_impulse_and_short_drift(self):
        R=.07;G=.002
        s=State([ring(64,R)],np.array([G]),np.array([.0015]),np.array([0.]))
        self.assertLess(abs(impulse(s)[2]/(G*np.pi*R**2)-1),.002)
        out=simulate(s,.005,.0025)
        self.assertLess(out['impulse_relative_drift'],.001)
        self.assertEqual(out['scientific_status'][:14],'FILAMENT_MODEL')

    def test_leapfrog_strict_multiple_swaps(self):
        r=leapfrog_screen([1,-1,1,-1,1],[0,0,0,0,0],[-1,1,-1,1,-1],[0]*5,.1,.1)
        self.assertTrue(r['preliminary_leapfrog_candidate'])
        r=leapfrog_screen([1,-1,1],[0]*3,[1]*3,[0]*3,.1,.1)
        self.assertFalse(r['preliminary_leapfrog_candidate'])

    def test_pressure_spectral_identity(self):
        n=16;L=2*np.pi
        x=np.arange(n)*L/n
        X,Y,Z=np.meshgrid(x,x,x,indexing='ij')
        v=np.stack([np.sin(X)*np.cos(Y)*np.cos(Z),-np.cos(X)*np.sin(Y)*np.cos(Z),np.zeros_like(X)],axis=-1)
        f=differential(v,L)
        self.assertLess(f['closure_algebra_relative'],1e-12)
        self.assertLess(f['divergence_relative'],1e-12)
        self.assertGreater(f['enstrophy_l2'],0)
        self.assertGreater(f['strain_l2'],0)

    def test_freeze_reveal_refuses_tamper_and_excludes_key(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'case';pub=prepare(p,'smoke',key_hex='20'*32)
            self.assertEqual(sum(x['split']=='holdout' for x in pub['cases']),2)
            self.assertEqual(len(pub['cases']),7)
            self.assertFalse(any('ruban' in x['case_id'].lower() for x in pub['cases']))
            rows=score(p)
            self.assertEqual(len(rows),7)
            self.assertTrue(all(x['scientific_verdict']=='INDETERMINATE' for x in rows))
            self.assertEqual(len(reveal(p)['rows']),7)
            bl,rev=make_archive(p)
            import zipfile
            with zipfile.ZipFile(bl) as z:
                self.assertTrue(all(not n.startswith('private/') for n in z.namelist()))
                self.assertTrue(all(not n.startswith('revealed/') for n in z.namelist()))
            with zipfile.ZipFile(rev) as z:self.assertTrue(any(n.startswith('private/') for n in z.namelist()))
            with (p/'blind/results/opaque_scoring.json').open('ab') as fd:fd.write(b'X')
            with self.assertRaisesRegex(RuntimeError,'FREEZE_MISMATCH'):reveal(p)

    def test_euler_missing_artifacts_is_not_pass(self):
        with tempfile.TemporaryDirectory() as t:
            ans=compare_euler_outputs(Path(t)/'CPU',Path(t)/'GPU')
            self.assertEqual(ans['status'],'NOT_EVALUABLE')

if __name__=='__main__':unittest.main(verbosity=2)
