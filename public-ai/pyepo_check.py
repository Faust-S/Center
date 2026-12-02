"""Original PyEPO SPO+ versus equal-budget MSE and classical cost estimates."""
import json
import numpy as np
import networkx as nx
import torch
import pyepo
from pyepo.data.shortestpath import genData
from pyepo.data.dataset import optDataset
from pyepo.model.ort.shortestpath import shortestPathModel
from pyepo.func import SPOPlus
from sklearn.preprocessing import PolynomialFeatures
from sklearn.linear_model import Ridge
from torch.utils.data import DataLoader

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
grid=(3,3)
model=shortestPathModel(grid)
g=nx.DiGraph()
g.add_edges_from(model.arcs)
index={e:i for i,e in enumerate(model.arcs)}
paths=nx.all_simple_paths(g,0,8)
masks=[]
for p in paths:
    row=np.zeros(model.num_cost)
    for e in zip(p,p[1:]): row[index[e]]=1
    masks.append(row)
M=np.array(masks)
assert len(M)==6
checks=0

def evaluate(pred,true):
    global checks
    pred=np.asarray(pred)
    true=np.asarray(true)
    losses=[]
    opt=[]
    for c,y in zip(pred,true):
        model.setObj(c)
        w,z=model.solve()
        w=np.asarray(w)
        assert any(np.allclose(w,r,atol=1e-6) for r in M)
        assert np.isclose(z,min(M@c),atol=1e-5)
        optimum=float(min(M@y))
        gap=float(w@y-optimum)
        assert gap>=-1e-6
        losses.append(max(0.,gap))
        opt.append(optimum)
        checks+=1
    return dict(mse=float(np.mean((pred-true)**2)),regret=float(np.mean(losses)),normalized_regret=float(sum(losses)/sum(opt)),optimal_fraction=float(np.mean(np.array(losses)<1e-6)))

def run(seed):
    # One generator call preserves its random cost mapping across the three splits.
    x,c=genData(320,5,grid,deg=4,noise_width=.1,seed=seed)
    x=torch.tensor(x,dtype=torch.float32)
    c=torch.tensor(c,dtype=torch.float32)
    ds=optDataset(model,x[:160].numpy(),c[:160].numpy())
    result={}
    for kind in ('mse','spo'):
        torch.manual_seed(seed+1000)
        net=torch.nn.Linear(5,model.num_cost)
        opt=torch.optim.Adam(net.parameters(),lr=.01)
        loss_fn=SPOPlus(model,processes=1) if kind=='spo' else torch.nn.MSELoss()
        loader=DataLoader(ds,batch_size=32,shuffle=False)
        start=net.weight.detach().clone()
        best=None
        for epoch in range(24):
            for feats,cost,w,z in loader:
                cp=net(feats)
                loss=loss_fn(cp,cost,w,z) if kind=='spo' else loss_fn(cp,cost)
                opt.zero_grad()
                loss.backward()
                assert torch.isfinite(loss) and all(torch.isfinite(p.grad).all() for p in net.parameters())
                opt.step()
            if epoch in (3,7,11,15,19,23):
                val=evaluate(net(x[160:224]).detach().numpy(),c[160:224].numpy())
                key=(val['regret'],epoch)
                if best is None or key<best[0]:
                    best=(key,{k:v.detach().clone() for k,v in net.state_dict().items()})
        assert not torch.equal(start,net.weight)
        net.load_state_dict(best[1])
        result[kind]=evaluate(net(x[224:]).detach().numpy(),c[224:].numpy())
        result[kind]['selected_epoch']=best[0][1]+1
    f=PolynomialFeatures(4,include_bias=False)
    xt=f.fit_transform(x[:160].numpy())
    xv=f.transform(x[160:224].numpy())
    test=f.transform(x[224:].numpy())
    ridge=[]
    for a in (.01,.1,1.,10.):
        r=Ridge(alpha=a).fit(xt,c[:160].numpy())
        ridge.append((evaluate(r.predict(xv),c[160:224].numpy())['regret'],a,r))
    _,a,r=min(ridge,key=lambda v:v[:2])
    result['polynomial_ridge']=evaluate(r.predict(test),c[224:].numpy())
    result['polynomial_ridge']['alpha']=a
    result['mean_cost']=evaluate(np.repeat(c[:160].mean(dim=0).numpy()[None,:],96,axis=0),c[224:].numpy())
    return dict(seed=seed,metrics=result)

runs=[run(seed) for seed in (42,43,44)]
print('PUBLIC_RESULT',json.dumps(dict(scope='native_spo_plus_adapted_grid_experiment',seeds=[42,43,44],train=160,validation=64,test=96,epochs=24,independent_solver_checks=checks,runs=runs,torch=torch.__version__),sort_keys=True,allow_nan=False))
