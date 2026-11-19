"""Regression of A086-v0.1.2 bridge to canonical Generator v0.4.0 RK4.

Does not modify original Euler Generator or attest a full 3-D Euler campaign.
"""
import os, unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from main import GeneratorRK4Adapter, generator_step, source_gate
from src.spectral import Euler, local_rk4


def reference_api_rk4(s,uh,x,dt):
    # Contract mirror of resolver.run.rk4_shared, for an offline regression.
    k1=s.rhs(uh);v1=s.interp(uh,x)
    h2=s.proj(uh+.5*dt*k1)
    k2=s.rhs(h2);v2=s.interp(h2,x+.5*dt*v1)
    h3=s.proj(uh+.5*dt*k2)
    k3=s.rhs(h3);v3=s.interp(h3,x+.5*dt*v2)
    h4=s.proj(uh+dt*k3)
    k4=s.rhs(h4);v4=s.interp(h4,x+dt*v3)
    return s.proj(uh+dt*(k1+2*k2+2*k3+k4)/6),x+dt*(v1+2*v2+2*v3+v4)/6

class GeneratorAdapterTests(unittest.TestCase):
    def field(self):
        e=Euler(16,7.)
        xx=e.mesh
        u=np.empty_like(xx)
        u[...,0]=np.sin(2*np.pi*xx[...,1]/e.box)
        u[...,1]=np.sin(2*np.pi*xx[...,2]/e.box)
        u[...,2]=np.sin(2*np.pi*xx[...,0]/e.box)
        uh=e.project(e.fft(u))
        x=np.array([[.1,.2,.3],[-.2,.0,.1],[.6,-.3,-.4]],dtype=float)
        return e,uh,x
    def test_contract_exposes_proj(self):
        e,uh,x=self.field(); adapter=GeneratorRK4Adapter(e)
        self.assertTrue(callable(adapter.proj))
        self.assertEqual(adapter.proj(uh).shape,uh.shape)
        self.assertTrue(np.allclose(adapter.rhs(uh),e.rhs(uh)))
        self.assertTrue(np.allclose(adapter.interp(uh,x),e.interp(uh,x)))
    def test_offline_generator_rk4_contract_parity(self):
        e,uh,x=self.field()
        a1,b1=reference_api_rk4(GeneratorRK4Adapter(e),uh,x,.003)
        a2,b2=local_rk4(e,uh,x,.003)
        self.assertLess(np.linalg.norm(a1-a2),1.e-13)
        self.assertLess(np.linalg.norm(b1-b2),1.e-13)
    @unittest.skipUnless(os.environ.get('SST_EULER_GENERATOR'),'Set SST_EULER_GENERATOR for real source-locked API regression')
    def test_real_v040_source_shared_rk4_parity(self):
        root=Path(os.environ['SST_EULER_GENERATOR'])
        source=source_gate(SimpleNamespace(generator=str(root),framework=None))
        self.assertEqual(source['generator']['status'],'VERIFIED_SOURCE')
        step,tag=generator_step(None,source)
        self.assertEqual(tag,'VERIFIED_GENERATOR_0.4.0_RK4_SHARED_USED')
        e,uh,x=self.field()
        a1,b1=step(e,uh,x,.003)
        a2,b2=local_rk4(e,uh,x,.003)
        self.assertLess(np.linalg.norm(a1-a2),1.e-13)
        self.assertLess(np.linalg.norm(b1-b2),1.e-13)

if __name__=='__main__':unittest.main()
