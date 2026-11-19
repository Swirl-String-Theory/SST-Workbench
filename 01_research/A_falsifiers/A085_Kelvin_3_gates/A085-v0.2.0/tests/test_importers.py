import importlib.util
from pathlib import Path
import numpy as np
import pytest
ROOT=Path(__file__).resolve().parents[1]

def load(path,name):
    sp=importlib.util.spec_from_file_location(name,ROOT/'tools'/path)
    mod=importlib.util.module_from_spec(sp);sp.loader.exec_module(mod);return mod

def test_importer_enforces_encounter_count(tmp_path):
    imp=load('import_euler_snapshots.py','imp')
    a=tmp_path/'raw.npz';np.savez(a,velocity=np.zeros((2,8,8,8,3)),time=np.array([0.,1.]))
    with pytest.raises(KeyError):imp.convert(a,tmp_path/'new.npz','velocity','time','encounter_count',10,2.,1.)

def test_importer_create_only_and_shape(tmp_path):
    imp=load('import_euler_snapshots.py','imp2')
    a=tmp_path/'raw.npz';dst=tmp_path/'new.npz'
    np.savez(a,velocity=np.zeros((2,3,8,8,8)),time=np.array([0.,1.]),encounter_count=np.array([0,1]))
    x=imp.convert(a,dst,'velocity','time','encounter_count',10,2.,1.)
    assert x['shape']==[2,8,8,8,3]
    with pytest.raises(FileExistsError):imp.convert(a,dst,'velocity','time','encounter_count',10,2.,1.)

def test_trilinear_periodic_constant_field():
    ex=load('extract_core_profile.py','extract')
    vv=np.zeros((8,8,8,3));vv[...,0]=2;vv[...,1]=-1;vv[...,2]=.5
    p=np.array([[0.,0.,0.],[30.,-44.,55.]])
    assert np.max(abs(ex.sample_periodic(vv,p,4.)-np.array([2,-1,.5])))<1e-13

def test_core_extract_constant_flow_zero_swirl():
    ex=load('extract_core_profile.py','extract2')
    theta=np.arange(40)*2*np.pi/40
    xyz=np.c_[np.cos(theta),np.sin(theta),np.zeros_like(theta)]
    vv=np.zeros((16,16,16,3));vv[...,0]=2;vv[...,1]=-1
    p=ex.extract(vv,xyz,np.array([.05,.08,.12]),5.,planes=5,theta_points=16)
    assert max(abs(x) for x in p['vtheta'])<1e-12
