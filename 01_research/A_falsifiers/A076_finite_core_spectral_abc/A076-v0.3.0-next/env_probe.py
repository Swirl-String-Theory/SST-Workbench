"""Read-only Intel Arc XPU environment probe for A076. No installs/changes."""
from __future__ import annotations
import argparse, importlib.util, sys

p = argparse.ArgumentParser()
p.add_argument('--require-xpu', action='store_true')
a = p.parse_args()
print('python_path =', sys.executable)
print('python_version =', sys.version.split()[0])
for module in ('numpy', 'pybind11', 'setuptools', 'pytest', 'torch'):
    print(f'{module}_installed =', importlib.util.find_spec(module) is not None)
try:
    import torch
    print('torch_version =', torch.__version__)
    print('torch_compiled_xpu =', getattr(torch.version, 'xpu', None))
    print('torch_compiled_cuda =', getattr(torch.version, 'cuda', None))
    ready = bool(hasattr(torch, 'xpu') and torch.xpu.is_available())
    print('xpu_available =', ready)
    if ready:
        print('xpu_name =', torch.xpu.get_device_name(0))
        x = torch.tensor([1.0, 2.0, 3.0], dtype=torch.float32, device='xpu:0')
        value = float(torch.sum(x * x).cpu())
        torch.xpu.synchronize()
        if abs(value - 14.0) > 1e-5:
            raise RuntimeError(f'unexpected XPU result: {value}')
        print('xpu_test = PASS (actual device tensor operation; not dynamics validation)')
    else:
        print('xpu_test = BLOCKED')
    if a.require_xpu:
        missing = [name for name in ('numpy', 'pybind11', 'setuptools')
                   if importlib.util.find_spec(name) is None]
        if not ready or missing:
            print('REQUIRED_ENV = BLOCKED; missing =', ','.join(missing))
            raise SystemExit(5)
        print('REQUIRED_ENV = READY_TO_TRY_FULL (not science PASS)')
except Exception as ex:
    print('xpu_test = ERROR:', type(ex).__name__, str(ex))
    if a.require_xpu:
        raise SystemExit(5)
