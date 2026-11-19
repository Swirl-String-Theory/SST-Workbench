"""No synthetic dual-backend PASS: framework matrix stays blocked until real GPU run."""
from sst_falsifier import progress

def run_backend_matrix(*,root,cfg,mode,output_dir,devices):
    return {'py':{'executed':False,'reason':'Framework backend adapter not wired; use run_all.py reference evidence'},
            'cpp':{'executed':False,'reason':'No pybind11 scientific implementation'},
            'gpu':{'executed':False,'reason':'No native GPU execution in official framework run; run_all.py checks hardware explicitly'}}
