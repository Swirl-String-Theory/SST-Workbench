@echo off
setlocal EnableExtensions
cd /d "%~dp0" || exit /b 15
set "VENV=%LOCALAPPDATA%\SST\gpu-envs\.venv-a080-cuda-sm61"
if defined SST_CUDA_PYTHON (
  echo [A080] SST_CUDA_PYTHON already points to %SST_CUDA_PYTHON%
  echo [A080] Create your own CUDA environment if necessary.
  exit /b 0
)
if not exist "%VENV%\Scripts\python.exe" (
  python -m venv "%VENV%" || exit /b 11
)
"%VENV%\Scripts\python.exe" -m pip install --upgrade pip || exit /b 12
"%VENV%\Scripts\python.exe" -m pip install -r requirements_a080.txt || exit /b 13
REM CUDA 12.6 build retains Pascal SM61; CUDA 13 defaults do NOT.
"%VENV%\Scripts\python.exe" -m pip install "torch==2.14.0" --index-url https://download.pytorch.org/whl/cu126 || exit /b 14
"%VENV%\Scripts\python.exe" -c "import torch; assert torch.version.cuda and torch.cuda.is_available(); print(torch.__version__,torch.version.cuda,torch.cuda.get_device_name(0),torch.cuda.get_device_capability(0))" || exit /b 15
echo [A080] CUDA Pascal separate environment is ready: %VENV%
exit /b 0
