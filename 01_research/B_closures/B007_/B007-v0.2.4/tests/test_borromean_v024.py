"""B007 v0.2.4: numerical and topology controls, fail-closed statuses."""
import numpy as np
import pytest
from src.topology_borromean import pairwise_linking,clearance_nonadjacent,conservative_isotopy
from src.external_links import normalized_parts
from src.geometry_refinement import refine_geometry
from src.borromean_qualification import initial_geometry,run_long,independent_gates,parser


def ring(center,plane,n=128):
    t=np.linspace(0,2*np.pi,n,endpoint=False);c=np.asarray(center)
    if plane=='xy':return c+np.column_stack((np.cos(t),np.sin(t),np.zeros(n)))
    if plane=='xz':return c+np.column_stack((np.cos(t),np.zeros(n),np.sin(t)))
    return c+np.column_stack((np.zeros(n),np.cos(t),np.sin(t)))


def test_unlink_pairwise_zero():
    p=[ring([0,0,0],'xy'),ring([4,0,0],'xy'),ring([8,0,0],'xy')]
    q=pairwise_linking(p)
    assert q['status']=='NUMERICALLY_CONSISTENT_PAIRWISE_INTEGER_LINKING'
    assert q['pairwise_integer_linking']==[0,0,0]
    assert q['milnor_mu123']=='UNRESOLVED'


def test_linking_crossing_detects_hopf():
    p=[ring([0,0,0],'xy'),ring([.5,0,0],'xz'),ring([6,0,0],'xy')]
    q=pairwise_linking(p)
    assert q['status']=='NUMERICALLY_CONSISTENT_PAIRWISE_INTEGER_LINKING'
    assert abs(q['pairwise_integer_linking'][0])==1
    assert q['pairwise_integer_linking'][1:]==[0,0]


def test_sparse_source_and_small_isotopy():
    for fam in ('BORRO_FLAT','BORRO_BALANCED'):
        p,_=normalized_parts(fam);q=pairwise_linking(p)
        assert q['pairwise_integer_linking']==[0,0,0]
        assert q['all_components_unknot_via_zero_self_crossings']==[True]*3
        r=refine_geometry(p,strength=.01,output_points=256)
        assert r['audit']['applied_strength']>0
        assert r['audit']['control_polygon_isotopy']['status']=='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND'
        assert not r['audit']['smooth_candidate_is_independent_source'] if 'smooth_candidate_is_independent_source' in r['audit'] else True


def test_large_move_no_false_isotopy_certificate():
    p,_=normalized_parts('BORRO_FLAT');g=clearance_nonadjacent(p)
    q=[x.copy() for x in p];q[0][2]+=np.array([1,1,1])
    assert conservative_isotopy(p,q,g)['status']!='NUMERICALLY_PASSED_SUFFICIENT_PL_ISOTOPY_BOUND'


def test_reported_milnor_not_inferred():
    _,_,q=initial_geometry('BORRO_BALANCED','original',.01,128)
    assert q['milnor_mu123']=='UNRESOLVED'
    assert q['topological_eligibility']=='PAIRWISE_ZERO_AND_UNKNOTTED_COMPONENTS_MILNOR_PENDING'


def test_matched_endtime_independent_gates():
    p,_=normalized_parts('BORRO_BALANCED')
    run=[]
    for n in [32,48,64]:
        for steps in [2,4,8]:
            d=run_long(p,3.4,n,steps,.001,[1/3]*3,.01)
            run.append({'n':n,'steps':steps,**d['metrics']})
            assert d['timeseries'][-1]['time']==.001
    g=independent_gates(run,[32,48,64],[2,4,8],.02)
    assert g['same_final_time_for_every_run']
    assert len(g['spatial_gates']['relative_errors'])==2
    assert len(g['temporal_gates']['relative_errors'])==2
    assert g['numerical_status']!='EULER_EQUILIBRIUM'


def test_cli_dry_run_validation():
    q=parser().parse_args(['--spatial-points','64,96,128','--time-steps','4,8,16','--dry-run'])
    assert q.geometry=='both'

def test_large_mixed_source_refinement_refused_early():
    p,_=normalized_parts('BORRO_5_5_6_TIGHT')
    r=refine_geometry(p,strength=.01,output_points=128)
    assert r['audit']['applied_strength']==0
    assert r['audit']['model_status']=='REFINEMENT_BLOCKED_SOURCE_CLEARANCE_UNVERIFIED'
    assert r['audit']['control_polygon_isotopy']['status']=='UNRESOLVED_NO_EXACT_SOURCE_CLEARANCE'
