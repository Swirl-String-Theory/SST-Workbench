import numpy as np
from free_euler.geometry import ring,torus,analytic_torus_integrals,bending_asymptotic,resample_closed,bending_star
from free_euler.static_energy import profile,static_record,energy_components


def test_ring_bending():
    assert abs(bending_star(ring(n=512))-4*np.pi**2)<0.002


def test_asymptotic_order_four():
    errs=[]
    for b in (.005,.01,.02):
        exact=analytic_torus_integrals(2,3,1,b,8192)['bend_star']
        errs.append(abs(exact-bending_asymptotic(2,3,1,b)))
    assert 15<errs[1]/errs[0]<17
    assert 15<errs[2]/errs[1]<17


def test_resampling_length():
    r=ring(1.,512)
    a=resample_closed(r,128)
    assert abs(np.linalg.norm(np.roll(a,-1,axis=0)-a,axis=1).sum()-2*np.pi)<.002


def test_energy_self_and_mutual_bilinear():
    c=ring(1.,64);p=profile('gaussian',.25)
    a=energy_components([c],p)
    b=energy_components([c,c],p)
    assert np.isclose(b['total'],4*a['total'],rtol=1e-11)
    assert np.isclose(b['mutual'][0]['cross_energy'],2*a['total'])


def test_profile_dependence():
    c=torus(n=128)
    a=static_record([c],profile('gaussian',.02),n=128)
    b=static_record([c],profile('mixture',.02),n=128)
    assert abs(a['energy']-b['energy'])>1.e-5
    assert np.isfinite(a['energy_ren_per_length'])


def test_renormalized_difference_no_reference_scale():
    c=ring(n=128);t=torus(n=128)
    p=profile('gaussian',.1)
    a=[static_record([x],p,R0=R,n=128) for R in (1.,2.) for x in (c,t)]
    assert np.isclose(a[0]['energy_ren_per_length']-a[1]['energy_ren_per_length'],
                      a[2]['energy_ren_per_length']-a[3]['energy_ren_per_length'])


def test_units_and_homothety():
    a=ring(1.,128)
    p=profile('gaussian',.2)
    base=static_record([a],p,rho=1,gamma=1,n=128)['energy']
    twice=static_record([2*a],profile('gaussian',.4),rho=1,gamma=1,n=128)['energy']
    scaled=static_record([a],p,rho=7,gamma=3,n=128)['energy']
    assert np.isclose(twice/base,2,rtol=1e-12)
    assert np.isclose(scaled/base,63,rtol=1e-12)
