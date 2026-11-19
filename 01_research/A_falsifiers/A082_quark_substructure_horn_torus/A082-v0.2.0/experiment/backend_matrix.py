"""Do not fabricate science counts for Framework's 2-of-3 backend contract.
The standalone independent torch GPU Euler path is not the native certified worker
required by the original Framework's DD32/FP64 auto backend matrix.
"""
def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    reason='No independently attested native A082 full-field Euler Framework science worker. Run separate verified run_all.cmd campaign.'
    return {k:{'executed':False,'reason':reason} for k in ('py','cpp','gpu')}
