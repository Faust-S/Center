"""Train original PPO machinery and compare with upstream Newsvendor policy."""
import json
import numpy as np
import torch
from gymnasium.wrappers import RescaleAction
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize
from gym_invmgmt import CoreEnv
from gym_invmgmt.utils import compute_kpis, compute_bullwhip
from run_heuristic import NewsvendorPolicy
from train_ppo import ENV_CONFIG, make_env

torch.set_num_threads(1)
# Shortened reproducible training, not the full author 200,000-step experiment.
vec=DummyVecEnv([make_env(seed=7)])
vec.seed(7)
norm=VecNormalize(vec,norm_obs=True,norm_reward=True,clip_obs=10.,gamma=.99)
agent=PPO('MlpPolicy',norm,learning_rate=3e-4,n_steps=512,batch_size=64,n_epochs=10,gamma=.99,gae_lambda=.95,clip_range=.2,ent_coef=.01,policy_kwargs=dict(net_arch=[256,256]),seed=7,device='cpu',verbose=0)
before=next(agent.policy.parameters()).detach().clone()
agent.learn(total_timesteps=8192)
assert agent.num_timesteps==8192 and not torch.equal(before,next(agent.policy.parameters()).detach())
norm.training=False
norm.norm_reward=False
frozen=norm.obs_rms.mean.copy()

def episode(seed,condition,policy):
    cfg={**ENV_CONFIG,'demand_config':dict(ENV_CONFIG['demand_config'])}
    if condition=='shock':
        cfg['demand_config'].update(type='shock',shock_time=15,shock_mag=2.)
    raw=CoreEnv(**cfg)
    env=RescaleAction(raw,min_action=-1.,max_action=1.) if policy=='ppo' else raw
    obs,_=env.reset(seed=seed)
    raw.action_space.seed(seed+500)
    rule=NewsvendorPolicy(raw) if policy=='newsvendor' else None
    total=0.
    while True:
        if policy=='ppo':
            action,_=agent.predict(norm.normalize_obs(obs),deterministic=True)
        elif policy=='newsvendor':
            action=rule.get_action(obs,raw.period)
            action=np.clip(action,raw.action_space.low,raw.action_space.high).astype(raw.action_space.dtype)
        else:
            action=raw.action_space.sample()
        obs,reward,terminated,truncated,_=env.step(action)
        assert np.isfinite(reward) and np.isfinite(obs).all()
        total+=reward
        if terminated or truncated: break
    k=compute_kpis(raw)
    bw=compute_bullwhip(raw)
    assert raw.period==30 and np.isclose(total,k['total_profit'])
    assert np.min(raw.X)>=-1e-6 and np.min(raw.Y)>=-1e-6
    assert 0<=k['fill_rate']<=1+1e-7
    assert np.isclose(k['total_demand'],k['total_sold']+k['total_backlog'])
    out={key:float(k[key]) for key in ('total_profit','total_demand','total_sold','fill_rate','total_backlog','avg_inventory')}
    ratio=bw['bullwhip_ratio']
    out['bullwhip_ratio']=float(ratio) if np.isfinite(ratio) else None
    demand=raw.D.copy()
    env.close()
    return out,demand

records=[]
for condition in ('stationary','shock'):
    for seed in range(100,110):
        results={}
        ds=[]
        for policy in ('newsvendor','random','ppo'):
            results[policy],d=episode(seed,condition,policy)
            ds.append(d)
        assert all(np.array_equal(d,ds[0]) for d in ds)
        records.append(dict(condition=condition,seed=seed,results=results))
assert np.array_equal(frozen,norm.obs_rms.mean)
norm.close()
print('PUBLIC_RESULT',json.dumps(dict(scope='native_ppo_short_training_not_full_paper',training_steps=8192,train_seed=7,eval_seeds=list(range(100,110)),paired_episode_groups=20,episodes=60,normalization_frozen=True,records=records),sort_keys=True,allow_nan=False))
