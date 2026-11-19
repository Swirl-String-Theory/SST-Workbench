"""A080 v0.3.10: build flags/toolchain-candidate tests, not device tests."""
from __future__ import annotations
from pathlib import Path
import build_native_sycl_dd32 as b

def test_windows_icxcl_enables_host_cpp_exceptions_and_sycl():
    cmd=b.command('icx-cl','C:/oneapi/icx-cl.exe','input.cpp','output.exe',platform_name='nt')
    assert '-fsycl' in cmd and '/EHsc' in cmd
    assert '/fp:precise' in cmd and '/std:c++17' in cmd
    assert '/Feoutput.exe' in cmd
    assert not any('fast-math' in v for v in cmd)

def test_windows_icx_also_enables_exceptions():
    cmd=b.command('icx','C:/oneapi/icx.exe','input.cpp','output.exe',platform_name='nt')
    assert '/EHsc' in cmd and '-fsycl' in cmd
    assert '-fno-fast-math' in cmd

def test_oneapi_compiler_priority(monkeypatch):
    found={'icx-cl':'x-cl.exe','icx':'x.exe'}
    monkeypatch.setattr(b.shutil,'which',lambda n: found.get(n))
    assert b.compilers('nt')==[('icx-cl','x-cl.exe'),('icx','x.exe')]

def test_canary_compile_contains_host_exceptions_and_device_kernel():
    assert 'throw std::runtime_error' in b.CANARY
    assert 'catch (const std::exception&)' in b.CANARY
    assert 'h.single_task' in b.CANARY

def test_existing_science_kernel_unchanged_from_v039():
    root=Path(__file__).resolve().parents[1]
    assert 'void rk4(' in (root/'native/sycl/a080_native_dd32_euler.cpp').read_text()
    assert 'sycl::gpu_selector_v' in (root/'native/sycl/a080_native_dd32_euler.cpp').read_text()
