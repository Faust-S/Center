"""Reproduce public documented examples without any private source or data."""
import json
import math
import runpy
import sys
from pathlib import Path
import importlib.metadata as md

def stockpyl():
    import stockpyl.eoq as eoq
    from stockpyl.ssm_serial import optimize_base_stock_levels, newsvendor_heuristic, expected_cost
    from stockpyl.instances import load_instance
    from scipy.optimize import minimize_scalar
    q,c=eoq.economic_order_quantity(fixed_cost=8,holding_cost=.225,demand_rate=1300)
    independent=minimize_scalar(lambda q:8*1300/q+.225*q/2,bounds=(1,2000),method='bounded')
    assert abs(q-304.0467800264368)<1e-6 and abs(c-68.41052550594829)<1e-6
    assert independent.success and abs(independent.x-q)<1e-3 and abs(independent.fun-c)<1e-8
    net=load_instance('example_6_1')
    s,cost=optimize_base_stock_levels(network=net)
    expected={1:6.5144388073261155,2:12.012332294949644,3:22.700237234889784}
    # Preserve the documented-default discrepancy as evidence, not a relaxed test.
    doc_match=all(abs(s[k]-v)<1e-5 for k,v in expected.items()) and abs(cost-47.668653127136345)<1e-5
    from scipy.stats import norm
    params=dict(x_num=100,d_num=10,ltd_lower_tail_prob=1-norm.cdf(4),ltd_upper_tail_prob=1-norm.cdf(4),sum_ltd_lower_tail_prob=1-norm.cdf(4),sum_ltd_upper_tail_prob=1-norm.cdf(8))
    tested_levels,tested_cost=optimize_base_stock_levels(network=net,**params)
    # These are the exact references in the pinned upstream test file.
    refs={1:6.599662958019763,2:11.99662958019757,3:22.790562824553184}
    assert all(abs(tested_levels[k]-v)<1e-5 for k,v in refs.items()),tested_levels
    assert abs(tested_cost-47.77466134840843)<1e-5,tested_cost
    heur=newsvendor_heuristic(network=net)
    hr={1:6.490880975286938,2:12.027434723327854,3:22.634032391786285}
    assert all(abs(heur[k]-v)<1e-5 for k,v in hr.items()),heur
    hc=expected_cost(heur,network=net)
    assert all(math.isfinite(v) for v in [cost,hc,tested_cost]) and min(cost,hc,tested_cost)>0
    print('PUBLIC_RESULT',json.dumps(dict(eoq=q,eoq_cost=c,documented_default_match=doc_match,default_levels=s,default_cost=cost,pinned_test_levels=tested_levels,pinned_test_cost=tested_cost,heuristic_levels=heur,heuristic_cost=hc,discretization=params),sort_keys=True))

def supplynetpy():
    ns=runpy.run_path(str(Path('examples/py/intro_simple.py').resolve()))
    st=ns['stats']
    assert st['demand_placed']==[5,300] and st['fulfillment_received']==[4,250],st
    assert st['demand_received']==[20,200] and st['demand_fulfilled']==[20,200],st
    assert st['shortage']==[0,0] and st['inventory_level']==100,st
    assert 50+st['fulfillment_received'][1]-st['demand_fulfilled'][1]==st['inventory_level']
    assert st['demand_placed'][1]-st['fulfillment_received'][1]==50
    assert ns['supplychainnet']['env'].now==20
    print('PUBLIC_RESULT',json.dumps(dict(simpy=md.version('simpy'),initial_stock=50,orders=st['demand_placed'],received=st['fulfillment_received'],served=st['demand_fulfilled'],closing_stock=st['inventory_level'],pipeline=50,reported_profit=st['profit']),sort_keys=True))

def mpi_sppy():
    import pyomo.environ as pyo
    import farmer
    from mpisppy.opt.ef import ExtensiveForm
    names=['Scen0','Scen1','Scen2']
    ef=ExtensiveForm({'solver':'appsi_highs'},names,farmer.scenario_creator,scenario_creator_kwargs={'num_scens':3,'use_integer':False},model_name='PublicFarmer')
    res=ef.solve_extensive_form()
    assert pyo.check_optimal_termination(res),res
    val=ef.get_objective_value()
    assert abs(val+108390)<1e-5,val
    root=ef.get_root_solution()
    for key,expected in [('WHEAT0',170),('CORN0',80),('SUGAR_BEETS0',250)]:
        assert abs(root['DevotedAcreage['+key+']']-expected)<1e-6,root
    for name,m in ef.scenarios():
        for key in m.CROPS:
            assert abs(pyo.value(m.DevotedAcreage[key])-root['DevotedAcreage['+key+']'])<1e-6
        for con in m.component_data_objects(pyo.Constraint,active=True):
            v=pyo.value(con.body)
            assert con.lower is None or v>=pyo.value(con.lower)-1e-6,con.name
            assert con.upper is None or v<=pyo.value(con.upper)+1e-6,con.name
    print('PUBLIC_RESULT',json.dumps(dict(expected_cost=val,root=root,pyomo=md.version('pyomo'),highspy=md.version('highspy'),scenarios=3),sort_keys=True))

if __name__=='__main__':
    {'stockpyl':stockpyl,'supplynetpy':supplynetpy,'mpi-sppy':mpi_sppy}[sys.argv[1]]()
