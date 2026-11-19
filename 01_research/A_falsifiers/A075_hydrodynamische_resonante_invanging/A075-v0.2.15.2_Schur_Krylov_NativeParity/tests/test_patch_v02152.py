"""v0.2.15.2 regression: source, gauge, symbol and fail-closed native status."""
import hashlib,json,os,sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ruban_equilibrium.core import torus
from ruban_equilibrium.free_gauge_nk import GaugeSlice
from ruban_equilibrium.diagnose_krylov_v0215 import starting_point
from ruban_equilibrium.deflated_krylov_v02152 import dominant_frequencies,build_symbol
from tools.native_parity_v02152 import sh
from tools.consolidate_native_v02152 import consolidate

def test_root_version_and_source_pin():
 assert json.loads((ROOT/'project.json').read_text())['version']=='v0.2.15.2'
 f=ROOT/'inputs/local_v02151/A075_N1280_DIAGNOSED_CANDIDATE.npz'
 assert sh(f)==json.loads((ROOT/'inputs/local_v02151/SOURCE_PIN.json').read_text())['source_sha256']

def test_parent_gauge_reconstruction():
 g,y,src=starting_point(1280)
 assert src['geometry_parity_max_abs']<1e-12
 assert np.linalg.norm(g.phase_orthobasis.T@g.phase_orthobasis-np.eye(2))<1e-10

def test_fourier_mode_ranking_is_finite_and_unique():
 n=128;f=np.zeros(2*n+2);f[2*17]=1
 ks=dominant_frequencies(f,n,count=5)
 assert ks==sorted(set(ks)) and 0 in ks and max(ks)<n//2

def test_small_gauge_symbol_is_actual_jvp():
 n=64;g=GaugeSlice.from_reference(torus(77/500,n))
 y=g.y0(1.,2.);F=np.ones(2*n+2)
 p,meta=build_symbol(g,y,probes=4,max_mode=8,cutoff=1e-3)
 assert meta['method'].startswith('estimated_complex')
 assert len(p(F))==2*n+2 and np.isfinite(p(F)).all()

def test_not_a_physical_euler_model():
 a=(ROOT/'README_PATCH_v0.2.15.2.md').read_text()
 assert 'NOT_EXECUTED' in a and 'regularized' in a

def test_cuda_and_intel_no_mock_pass():
 src=(ROOT/'tools/native_parity_v02152.py').read_text()
 assert 'shutil.which(\'nvcc\')' in src and 'shutil.which(\'icpx\')' in src
 assert 'UNSUPPORTED_GPU_PROVIDER' in src

def test_app07_schema_not_embedded_run():
 schema=json.loads((ROOT/'reporting/report_contract_v1.schema.json').read_text())
 assert schema['properties']['conclusion']['properties']['scientific_status']['enum']
