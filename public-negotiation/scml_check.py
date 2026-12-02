"""Public original SCML OneShot environments, with matched generated configurations."""
import copy
import json
import random
import numpy as np
from scml.oneshot import PLACEHOLDER_AGENT_PREFIX
from scml.oneshot.agents import GreedySyncAgent, RandomOneShotAgent
from scml.oneshot.common import is_system_agent
from scml.oneshot.world import SCML2024OneShotWorld

rows=[]
for seed in (31,32,33):
    random.seed(seed);np.random.seed(seed)
    old=(PLACEHOLDER_AGENT_PREFIX+"0",PLACEHOLDER_AGENT_PREFIX+"1")
    cfg=SCML2024OneShotWorld.generate(old,agent_params=None,n_steps=10,random_agent_types=True,construct_graphs=True)
    for name,new in (("random",(RandomOneShotAgent,RandomOneShotAgent)),("greedy",(GreedySyncAgent,GreedySyncAgent)),("mixed",(GreedySyncAgent,RandomOneShotAgent))):
        random.seed(seed+100);np.random.seed(seed+100)
        w=SCML2024OneShotWorld(**SCML2024OneShotWorld.replace_agents(copy.deepcopy(cfg),old,new,None))
        w.run()
        scores={aid:float(v) for aid,v in w.scores().items() if not is_system_agent(aid)}
        assert scores and all(np.isfinite(list(scores.values())))
        balances={aid:float(w.initial_balances[aid]) for aid in scores}
        bankrupt=sum(bool(w.is_bankrupt[aid]) for aid in scores)
        contract_count=len(w.saved_contracts)
        executed=len(w.contracts_executed)
        internal=[c for c in w.saved_contracts if all(not is_system_agent(a) for a in c["partners"])]
        assert all(len(c["partners"])==2 for c in internal)
        rows.append(dict(seed=seed,policy=name,agents=len(scores),initial_balances=sorted(balances.values()),scores=sorted(scores.values()),bankrupt=bankrupt,contracts=contract_count,internal_contracts=len(internal),executed=executed,steps=int(w.current_step)))
    assert rows[-3]["initial_balances"]==rows[-2]["initial_balances"]==rows[-1]["initial_balances"]
assert len(rows)==9 and all(r["steps"]==10 for r in rows)
print("SCML_RESULT",json.dumps(dict(scope="original_SCML2024_oneshot_matched_configurations",worlds=len(rows),rows=rows),allow_nan=False,sort_keys=True))
