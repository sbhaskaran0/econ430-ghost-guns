"""Two-period collapse check: county-level Δlog(ghost share) on dose, HC3 SEs (58 obs)."""
import numpy as np, pandas as pd, statsmodels.api as sm, sim

def collapsed(beta, trend_sd):
    rng = sim.rng
    s = sim.shares() * 4500
    r = rng.lognormal(0, 0.4, sim.C); trend = rng.normal(0, trend_sd, sim.C)
    td = (r - r.mean()) / r.std()
    out = []
    for c in range(sim.C):
        S = rng.poisson(s[c], sim.T) + 1
        mu = S * sim.m_t * r[c] * np.exp(beta*td[c]*sim.post + trend[c]*sim.tyears + rng.normal(0, .15, sim.T))
        G = rng.poisson(np.minimum(mu, S*.95))
        pre, mid, po = slice(0, 36), slice(36, 42), slice(42, 72)
        out.append((G[pre].sum()/S[pre].sum(), G[po].sum(), S[po].sum(), G[pre].sum(), S[pre].sum()))
    d = pd.DataFrame(out, columns=["dose", "Gpo", "Spo", "Gpre", "Spre"])
    d = d[(d.Gpo > 0) & (d.Gpre > 0)]
    y = np.log(d.Gpo/d.Spo) - np.log(d.Gpre/d.Spre)
    x = (d.dose - d.dose.mean())/d.dose.std()
    f = sm.WLS(y, sm.add_constant(x), weights=np.ones(len(d))).fit(cov_type="HC3")
    return f.params.iloc[1], f.bse.iloc[1]

for tsd in (0.05, 0.0):
    for b in (0.0, -0.05, -0.10):
        res = np.array([collapsed(b, tsd) for _ in range(400)])
        print(f"trend_sd={tsd} beta={b:+.2f} est={res[:,0].mean():+.3f} se={res[:,1].mean():.3f} sd={res[:,0].std():.3f} reject={np.mean(np.abs(res[:,0]/res[:,1])>1.96):.2f}")
