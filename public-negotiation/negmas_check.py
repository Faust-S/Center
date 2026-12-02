"""Original SAO strategies against finite public toy agendas and exact reservation checks."""
import itertools
import json
import math
import random
import numpy as np
from negmas import SAOMechanism, make_issue, AspirationNegotiator, NaiveTitForTatNegotiator
from negmas.gb.negotiators.micro import MiCRONegotiator
from negmas.sao.negotiators.timebased import BoulwareTBNegotiator
from negmas.preferences import LinearAdditiveUtilityFunction
from negmas.preferences.value_fun import TableFun

# One generic procurement agreement (quantity, price per unit, delivery day).
# Compare the exact mutually acceptable frontier to actual negotiated offers.
# No private economic model or real transactions.
rows=[]
types={"boulware":BoulwareTBNegotiator,"aspiration":AspirationNegotiator,"micro":MiCRONegotiator}
def menu(budget):
    return [(q,p,t) for q,p,t in itertools.product((2,4,6),(3,4,5,6,7),(1,2,3)) if q*p<=budget and q<=4]
def profits(o):
    q,p,t=o
    return (q*(8-p)-2*(t-1),q*(p-3)-(3-t))
def case(budget,rb,rs,steps,ba,sa,seed):
    random.seed(seed);np.random.seed(seed)
    opts=menu(budget)
    names={str(i):o for i,o in enumerate(opts)}
    utils=[{k:profits(o)[i] for k,o in names.items()} for i in range(2)]
    valid=[o for o in opts if profits(o)[0]>=rb and profits(o)[1]>=rs]
    best=max((sum(profits(o)) for o in valid),default=None)
    s=SAOMechanism(issues=[make_issue(name="contract",values=list(names))],n_steps=steps,time_limit=None)
    f=[LinearAdditiveUtilityFunction(values=[TableFun(u)],outcome_space=s.outcome_space,reserved_value=r) for u,r in zip(utils,(rb,rs))]
    assert s.add(types[ba](name="buyer"),ufun=f[0])
    assert s.add(types[sa](name="seller"),ufun=f[1])
    s.run()
    deal=None if s.agreement is None else names[str(s.agreement[0])]
    result=None if deal is None else profits(deal)
    if deal is not None:
        assert deal in opts
        assert np.allclose([float(u(s.agreement)) for u in f],result)
    ir=deal is not None and result[0]>=rb and result[1]>=rs
    approved=deal is not None and ir
    return dict(budget=budget,reservation=[rb,rs],steps=steps,policies=[ba,sa],seed=seed,mutually_acceptable=len(valid),best_joint=best,agreement=deal,profits=result,individually_acceptable=bool(ir),approved=bool(approved),regret=None if not approved else best-sum(result),rounds=int(s.state.step))
for budget,rb,rs in [(28,0,0),(12,4,2),(8,8,5)]:
    for steps in (5,30):
        for ba,sa in [("boulware","boulware"),("aspiration","micro"),("micro","micro")]:
            for seed in (11,12,13):rows.append(case(budget,rb,rs,steps,ba,sa,seed))
assert len(rows)==54
assert all(r["regret"] is None or r["regret"]>=0 for r in rows)
# Cross-check no agreement is ever approved in a domain with no individually rational offer.
assert not any(r["approved"] for r in rows if r["mutually_acceptable"]==0)
print("NEGOTIATION_RESULT",json.dumps(dict(scope="original_SAO_native_strategies_generic_finite_agenda",cases=len(rows),rows=rows),allow_nan=False,sort_keys=True))
