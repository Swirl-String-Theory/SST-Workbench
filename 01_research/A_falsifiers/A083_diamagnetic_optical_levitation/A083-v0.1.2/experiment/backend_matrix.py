"""Fail-closed actual backend hook. GPU screening is available via run_a083_gpu_cuda.cmd,
but must not be passed off as framework-native CUDA GPU attestation."""
from sst_falsifier import progress

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
  return {k:{'executed':False,'reason':'Framework native scientific kernel not supplied for this category; external reference/GPU diagnostic runners are distinct'} for k in ('py','cpp','gpu')}
