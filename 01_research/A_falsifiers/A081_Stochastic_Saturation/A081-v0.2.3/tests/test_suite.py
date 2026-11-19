"""Source-independent engineering tests; not CPU/GPU Euler validation."""
import math
import numpy as np
import pytest
from src.suite import scenarios,convergence_summary,relative_observable_error
from src.workflow import command_cpu,command_gpu,attest_device
from src.analysis import model_exp, model_selection


def test_fixed_final_time_per_profile():
    for profile in ('smoke','convergence','qualification'):
        cases=scenarios(profile)
        assert len(set(s.final_time for s in cases))==1
        for s in cases:
            assert math.isclose(s.final_time/s.dt,round(s.final_time/s.dt),abs_tol=1e-10)
            assert s.to_dict()['samples']==round(s.final_time/s.dt)+1


def test_four_retained_core_cells_not_claimed_at_n32():
    s=scenarios('smoke')[0]
    assert s.to_dict()['nominal_core_cells']==pytest.approx(.4928)
    assert s.to_dict()['retained_spectral_core_cells']==pytest.approx(.328533333333)
    assert all(s.to_dict()['retained_spectral_core_cells']>=4 for s in scenarios('qualification') if s.family=='spatial')
    assert all(s.to_dict()['retained_spectral_core_cells']<4 for s in scenarios('convergence') if s.family=='spatial')


def test_model_selection_with_insufficient_samples_refuses_claim():
    t=np.linspace(0,0.02,11)
    fit=model_selection(t,model_exp(t,.1,.02))
    assert fit['status']=='INCONCLUSIVE'
    assert not fit['models']


def test_backend_commands_are_separate_and_gpu_must_execute():
    sc=scenarios('smoke')[0]
    cpu=command_cpu(sc,'A075','OUT_CPU')
    arc=command_gpu(sc,'arc','GENERATOR','A075','OUT_GPU')
    cuda=command_gpu(sc,'cuda','GENERATOR','A075','OUT_GPU')
    assert 'resolver.run' in cpu
    assert 'resolver.gpu_run' in arc
    assert '--execute' in arc and '--device' in arc and 'xpu' in arc
    assert 'src.cuda_worker' in cuda
    assert 'resolver.run' not in arc and 'resolver.run' not in cuda


def test_convergence_requires_real_three_level_data():
    assert convergence_summary({},minimum_samples=16)['spatial']['status']=='NOT_EXECUTED'
    sc=scenarios('convergence')[1]
    t=np.linspace(0,sc.final_time,31)
    one={sc.id:{'scenario':sc,'trace':{'t':t,'q':np.zeros_like(t)}}}
    d=convergence_summary(one)
    assert d['spatial']['status']=='NOT_EVALUABLE'
    assert d['temporal']['status']=='NOT_EVALUABLE'


def test_observable_error_finite_at_zero():
    e=relative_observable_error(np.zeros(5),np.zeros(5))
    assert e['max_absolute_q_difference']==0
    assert e['relative_to_q_dynamic_range']==0


def test_hypothesis_not_promoted_by_exact_synthetic_fit():
    t=np.linspace(0.,20.,61)
    fit=model_selection(t,model_exp(t,.1,1.))
    assert fit['status']=='SCREEN_ONLY'  # AICc cannot close physical G7/G8/G9


def test_run_plan_does_not_force_gpu_probe(monkeypatch):
    # run planning does not invoke attest_device or the scientific solver
    from src import workflow
    def forbidden(*args,**kwargs):raise AssertionError('plan attempted solver/device')
    monkeypatch.setattr(workflow,'attest_device',forbidden)
    monkeypatch.setattr(workflow,'invoke',forbidden)
    assert len(scenarios('qualification'))==9
