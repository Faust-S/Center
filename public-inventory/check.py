"""Original InvAgent environment and fixed policies, without an LLM or Ray cluster."""
import json
import numpy as np
from env import env_creator
from config import env_configs
from baseline import FixedPolicy

def episode(name,policy,seed):
    cfg=env_configs[name]
    e=env_creator(cfg)
    fixed=FixedPolicy(e.agent_observation_space,e.agent_action_space,{'env_config':cfg})
    states,_=e.reset(seed=seed)
    initial=int(sum(e.inventories[:,0]))
    historical_changes=0
    total=0
    while True:
        parsed=e.parse_state(states)
        acts={k:fixed.get_fixed_inventory_action(v,policy_name=policy) for k,v in parsed.items()}
        assert all(e.agent_action_space.contains(a) for a in acts.values())
        pre=e.inventories[:,e.period].copy()
        states,rewards,terms,truncs,_=e.step(acts)
        t=e.period
        inbound=np.array([e.arriving_orders[m,t-e.lead_times[m]] if t>=e.lead_times[m] else 0 for m in range(e.num_stages)])
        assert np.array_equal(e.inventories[:,t],pre+inbound-e.sales[:,t])
        if not np.array_equal(e.inventories[:,t-1],pre):historical_changes+=1
        assert np.all(e.inventories[:,t]>=0) and np.all(e.backlogs[:,t]>=0)
        assert np.array_equal(e.sales[1:,t],e.arriving_orders[:-1,t])
        assert e.demands[1:t+1].sum()==e.sales[0,1:t+1].sum()+e.backlogs[0,t]
        pipeline=sum(int(e.arriving_orders[m,k]) for m in range(e.num_stages) for k in range(1,t+1) if k+e.lead_times[m]>t)
        assert initial+e.arriving_orders[-1,1:t+1].sum()==int(e.inventories[:,t].sum()+pipeline+e.sales[0,1:t+1].sum())
        total+=sum(rewards.values())
        assert all(int(rewards[k])==int(e.profits[m,t]) for m,k in enumerate(acts))
        if terms['__all__'] or truncs['__all__']: break
    assert e.period==cfg['num_periods'] and total==e.total_profits.sum()
    return dict(total_profit=int(total),owner_profit=e.profits.sum(axis=1).tolist(),demand=e.demands.tolist(),sold=int(e.sales[0,:].sum()),closing_inventory=e.inventories[:,-1].tolist(),closing_backlog=e.backlogs[:,-1].tolist(),historical_snapshot_mutations=int(historical_changes))

rows=[]
for name in env_configs:
    for seed in range(100,105):
        sale=episode(name,'sale',seed)
        production=episode(name,'production',seed)
        assert sale['demand']==production['demand']
        rows.append(dict(config=name,seed=seed,sale=sale,production=production))

cfg=env_configs['two_agent']
e=env_creator(cfg)
fixed=FixedPolicy(e.agent_observation_space,e.agent_action_space,{'env_config':cfg})
s,_=e.reset(seed=0)
parsed=e.parse_state(s)['stage_0']
low=fixed.get_fixed_inventory_action(parsed,'sale',safety_ratio=.1)
high=fixed.get_fixed_inventory_action(parsed,'sale',safety_ratio=10.)
# Check a nonzero order case as well.
test=parsed.copy()
test.update(sales=[4,4],inventory=0,upstream_backlog=0,deliveries=[0,0],backlog=0)
lo2=fixed.get_fixed_inventory_action(test,'sale',safety_ratio=.1)
hi2=fixed.get_fixed_inventory_action(test,'sale',safety_ratio=10.)
assert low==high and lo2==hi2 and lo2>0

def invalid(value):
    raw=env_creator(cfg)
    raw.reset(seed=0)
    acts={'stage_0':0,'stage_1':value}
    assert not raw.agent_action_space.contains(value)
    try:
        raw.step(acts)
    except (AssertionError,ValueError,TypeError):
        return dict(rejected=True)
    return dict(rejected=False,stored=int(raw.orders[-1,1]),released=int(raw.arriving_orders[-1,1]))
probes=dict(fractional=invalid(1.5),over_action_bound=invalid(int(e.agent_action_space.n)+1),safety_ratio_changes_action=bool(lo2!=hi2))
assert not probes['safety_ratio_changes_action']
print('PUBLIC_RESULT',json.dumps(dict(scope='original_invagent_fixed_policy_not_llm_or_marl_training',configs=list(env_configs),paired_groups=len(rows),episodes=2*len(rows),records=rows,probes=probes,total_historical_snapshot_mutations=sum(r[k]['historical_snapshot_mutations'] for r in rows for k in ('sale','production'))),sort_keys=True,allow_nan=False))
