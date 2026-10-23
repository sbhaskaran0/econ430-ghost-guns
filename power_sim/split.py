"""Split-sample dose: dose from 2019-20, estimation on 2021-24 (dose window excluded)."""
import numpy as np, pandas as pd, statsmodels.api as sm, sim
rng = sim.rng
def gen(beta, trend_sd):
    s = sim.shares()*4500; r = rng.lognormal(0,.4,sim.C); tr = rng.normal(0,trend_sd,sim.C)
    td = (r-r.mean())/r.std(); rows=[]
    for c in range(sim.C):
        S = rng.poisson(s[c], sim.T)+1
        mu = S*sim.m_t*r[c]*np.exp(beta*td[c]*sim.post + tr[c]*sim.tyears + rng.normal(0,.15,sim.T))
        rows.append(pd.DataFrame({"c":c,"t":np.arange(sim.T),"S":S,"G":rng.poisson(np.minimum(mu,S*.95)),"post":sim.post}))
    return pd.concat(rows)
def ppml(d, dose_win, est_from):
    w = d[d.t.isin(dose_win)].groupby("c")[["G","S"]].sum(); dose = w.G/w.S
    d = d[d.t >= est_from].copy(); d["x"] = d.c.map((dose-dose.mean())/dose.std())*d.post
    X = pd.get_dummies(d[["c","t"]].astype(str), drop_first=True).astype(float); X.insert(0,"x",d.x.values)
    f = sm.GLM(d.G.values, sm.add_constant(X).values, family=sm.families.Poisson(), offset=np.log(d.S.values)).fit(cov_type="cluster", cov_kwds={"groups":d.c.values})
    return f.params[1], f.bse[1]
for tsd in (0.0, 0.05):
    for b in (0.0, -0.05, -0.10):
        a=[];z=[]
        for _ in range(60):
            d = gen(b, tsd)
            a.append(ppml(d, range(0,36), 0))     # same-window dose (baseline design)
            z.append(ppml(d, range(0,24), 24))    # split: dose 2019-20, estimate 2021-24
        a=np.array(a); z=np.array(z)
        print(f"trend_sd={tsd} beta={b:+.2f} | same-window est={a[:,0].mean():+.3f} rej={np.mean(abs(a[:,0]/a[:,1])>1.96):.2f} | split est={z[:,0].mean():+.3f} se={z[:,1].mean():.3f} sd={z[:,0].std():.3f} rej={np.mean(abs(z[:,0]/z[:,1])>1.96):.2f}", flush=True)
