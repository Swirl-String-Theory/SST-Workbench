"""Host-only FP64 routing and attestation tests; no NVIDIA device on CI."""
import json
from pathlib import Path
from unittest.mock import Mock
import numpy as np
import pytest
import sst_falsifier.cuda_dd32 as cuda
from sst_falsifier.auto_backend_matrix import _record,_gpu_probe
from tools.verify_a999_release import native_gpu_provenance_ok


def test_native_fp64_device_kernel_exists_without_float32_shortcut():
    text=(Path(__file__).parents[1]/'instance_template/native/cuda/cuda_dd32.cu').read_text()
    assert '__global__ void biot_savart_fp64(const double*' in text
    assert 'biot_savart_fp64<<<' in text
    assert 'SSTFP641' in text
    assert 'if(argc==4 && std::string(argv[1])=="--precision=fp64")' in text
    assert 'prop.major>1' in text
    assert '--precision=fp64' in text


def test_cuda_probe_rejects_device_without_native_fp64(monkeypatch,tmp_path):
    monkeypatch.setattr(cuda,'build_worker',lambda root:{'success':True,'binary_sha256':'a'*64})
    monkeypatch.setattr(cuda,'_build_env',lambda:{})
    monkeypatch.setattr(cuda.subprocess,'run',lambda *args,**kwargs: Mock(returncode=0,stdout=json.dumps({'fp64':False,'device_name':'simulated'})))
    d=cuda.probe_worker(tmp_path,precision='float64')
    assert not d['available'] and 'Native FP64 unavailable' in d['error']
    d=cuda.probe_worker(tmp_path,precision='dd32')
    assert d['available'] and d['precision']=='dd32-fp32x2'


def test_cuda_probe_reports_native_fp64_if_supported(monkeypatch,tmp_path):
    monkeypatch.setattr(cuda,'build_worker',lambda root:{'success':True,'binary_sha256':'b'*64,'fingerprint_sha256':'c'*64})
    monkeypatch.setattr(cuda,'_build_env',lambda:{})
    monkeypatch.setattr(cuda.subprocess,'run',lambda *args,**kwargs: Mock(returncode=0,stdout=json.dumps({'fp64':True,'device_name':'simulated GTX 1060','compute_capability':'6.1'})))
    d=cuda.probe_worker(tmp_path,precision='float64')
    assert d['available'] and d['precision']=='float64'
    assert d['fp64'] is True


def test_cuda_fp64_wire_protocol_and_actual_identity(monkeypatch,tmp_path):
    src=tmp_path/'native/cuda/cuda_dd32.cu';src.parent.mkdir(parents=True);src.write_text('// fake SOURCE for host protocol test')
    exe=cuda.executable(tmp_path);exe.parent.mkdir(parents=True);exe.write_bytes(b'synthetic executable')
    monkeypatch.setattr(cuda,'probe_worker',lambda root,precision:{'available':True,'device_name':'simulated','binary_sha256':'x'*64,'compute_capability':'6.1','build':{'fingerprint_sha256':'y'*64}})
    monkeypatch.setattr(cuda,'_build_env',lambda:{})
    def simulated_worker(argv,**kwargs):
        assert argv[1]=='--precision=fp64'
        assert Path(argv[2]).read_bytes()[:8]==b'SSTFP641'
        Path(argv[3]).write_bytes(np.zeros((2,3),dtype=np.float64).tobytes())
        return Mock(returncode=0,stdout='',stderr='')
    monkeypatch.setattr(cuda.subprocess,'run',simulated_worker)
    p=np.array([[0.,0,0],[1,0,0],[0,1,0]]);q=np.ones((2,3))
    result,attestation=cuda.biot_savart(tmp_path,p,q,precision='float64')
    assert result.shape==(2,3)
    assert attestation.actual_backend=='cuda-native-fp64'
    assert attestation.precision=='float64'
    assert attestation.metrics['ieee_fp64'] is True


def test_float32_evidence_cannot_pass_fp64_gate(tmp_path):
    root=tmp_path/'instance';root.mkdir();out=root/'outputs';out.mkdir()
    src=root/'native/cuda/cuda_dd32.cu';src.parent.mkdir(parents=True);src.write_text('// numerical source')
    ev=out/'gpu.json';ev.write_text(json.dumps({'actual_backend':'cuda-native-fp64','executed':True,'input_sha256':'a'*64,'observable':[1.], 'precision':'float32','physical_final_time':None,'device_type':'cuda'}))
    import hashlib
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    claim={'actual_backend':'cuda-native-fp64','executed':True,'source_path':str(src),'source_sha256':h(src),'evidence_path':str(ev),'evidence_sha256':h(ev),'observable':[1.],'input_sha256':'a'*64}
    r=_record('gpu',claim,{'available':True},root,out,'cuda','float64')
    assert r['status']=='REJECTED' and 'Native FP64 precision policy violated' in r['reason']


def test_windows_native_path_not_falsely_rejected():
    gpu={'status':'EXECUTED','scientific_execution':True,'evidence_sha256':'d'*64,'source_sha256':'a'*64,'source_path':r'native\cuda\cuda_dd32.cu'}
    probe={'native_worker':{'build':{'success':True}}}
    assert native_gpu_provenance_ok(gpu,probe)
    gpu['source_path']=r'native\..\other.cu'
    assert not native_gpu_provenance_ok(gpu,probe)
    gpu['source_path']=r'native\cuda\cuda_dd32.cu';gpu['evidence_sha256']=''
    assert not native_gpu_provenance_ok(gpu,probe)


def test_default_precision_is_provider_specific():
    source=(Path(__file__).parents[1]/'tools/prepare_a999_e010.py').read_text()
    assert "'float64' if provider=='cuda' else 'dd32'" in source
    assert "choices=('dd32','float32','float64'),default=None" in source
    assert '--precision=fp64' in (Path(__file__).parents[1]/'sst_falsifier/cuda_dd32.py').read_text()


def test_auto_precision_routes_without_implicit_fallback():
    from sst_falsifier.auto_backend_matrix import resolve_gpu_precision
    assert resolve_gpu_precision('intel','auto')=='dd32'
    assert resolve_gpu_precision('cuda','auto')=='float64'
    assert resolve_gpu_precision('cuda','dd32')=='dd32'
    with pytest.raises(ValueError,match='requires CUDA'):
        resolve_gpu_precision('intel','float64')
    with pytest.raises(ValueError):resolve_gpu_precision('cuda','unknown')
