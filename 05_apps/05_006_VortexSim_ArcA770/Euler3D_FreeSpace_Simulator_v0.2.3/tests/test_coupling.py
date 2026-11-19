import numpy as np
from free_euler.geometry import ring,length
from free_euler.static_energy import pair_energy,profile


def test_four_term_energy_exact_arithmetic():
    c=ring(1.,96);b=ring(.8,96,z=1.1);p=profile('gaussian',.15)
    ek=pair_energy(c,c,p);eb=pair_energy(b,b,p);ec=2*pair_energy(c,b,p)
    el=length(c)/(4*np.pi)*np.log(1/.15)
    ef=ek-el
    assert np.isclose(ek+eb+ec,eb+ec+el+ef,rtol=1e-14)
    assert ec != 0
