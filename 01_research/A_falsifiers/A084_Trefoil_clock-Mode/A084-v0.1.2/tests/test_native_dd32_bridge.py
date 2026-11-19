import hashlib, json
from pathlib import Path
import numpy as np
import pytest
from trefoil_clock.native_dd32_bridge import ROOT,SOURCE_PINS,check_pins,validate,host_initial_fields,run

def cfg():return json.loads((ROOT/'configs/native_smoke_n16.json').read_text())

def test_pin_source_unchanged():
 assert check_pins()==SOURCE_PINS
 assert all(len(h)==64 for h in SOURCE_PINS.values())

def test_native_power_of_two_refuses_208():
 c=cfg();c['N']=208
 with pytest.raises(ValueError,match='power-of-two'):validate(c)

def test_safe_memory_gate():
 c=cfg();c['N']=256;c['L']=4.;c['core_radius']=.12
 p=validate(c)
 assert p['qualification_resolution_screen']
 assert p['memory_screen']=='BLOCKED_ESTIMATED_VRAM'
 assert p['dd32_memory_estimate_gib']>20

def test_small_grid_is_only_screen():
 assert validate(cfg())['qualification_resolution_screen'] is False

def test_input_contract_repeatable_and_divergence_free():
 c=cfg();arr,(base,twist,kick),solver=host_initial_fields(c)
 assert arr.shape==(9*16**3,) and arr.dtype==np.dtype('<f8')
 assert np.array_equal(arr[:3*16**3].reshape(base.shape),base)
 assert solver.div_rms(base)<1e-9
 assert solver.div_rms(twist)<1e-9
 assert solver.div_rms(kick)<1e-9
 assert np.linalg.norm(kick)>0 and np.linalg.norm(twist)>0

def test_dd32_absent_binary_no_fp32_fallback(tmp_path):
 c=cfg()
 with pytest.raises(RuntimeError, match='NATIVE_BINARY_NOT_BUILT'):
  run(c,'intel-dd32',output=tmp_path/'native',binary=tmp_path/'missing.exe')
 assert not (tmp_path/'native').exists()

def test_preflight_is_not_science():
 p=run(cfg(),'intel-dd32',preflight_only=True)
 assert p['science_executed'] is False
 assert p['source_identity']['status']=='NOT_VERIFIED'

def test_cpu_pair_is_not_eigenmode(tmp_path):
 p=run(cfg(),'cpu',output=tmp_path/'cpu')
 assert p['gates']['G4_INTRINSIC_EIGENMODE']=='BLOCKED'
 assert p['gates']['G6_SAME_MODE_MKG']=='BLOCKED'
 assert p['receipt']['actual_gpu'] is False
 assert len(p['numerical_result']['results'])==3
 assert all(r['steps']>0 and r['t_end']>0 for r in p['numerical_result']['results'])
 assert (tmp_path/'cpu'/'OUTPUT_MANIFEST.json').is_file()

def test_blocked_memory_prevents_native_execution(tmp_path):
 c=cfg();c['N']=256;c['L']=4.;c['core_radius']=.12
 with pytest.raises(RuntimeError,match='DD32_VRAM_PREFLIGHT_FAIL'):
  run(c,'intel-dd32',output=tmp_path/'gpu',binary=tmp_path/'missing.exe')
 assert not (tmp_path/'gpu').exists()

def test_auto_dt_config_n208_and_fixed_endtime():
 c=json.loads((ROOT/'configs/qualification_Ruban_n208_L4_auto.json').read_text())
 assert c['auto_dt'] is True and c['dt']==.0005 and c['final_time']==1
 assert c['cfl_limit']==.2 and c['cfl_safety']==.8
