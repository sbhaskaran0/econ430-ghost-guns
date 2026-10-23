"""Power simulation for design 1: dose-response PPML on a county-month panel.

Assumptions (from CA DOJ figures, see chat):
- 58 counties; top-5 shares of crime guns 17.4/13.6/7.6/6.3/5.2%, rest lognormal.
- ~4,500 crime guns recovered per month statewide.
- Statewide ghost share path: 3% (2019), 10% (2020), 20% (2021), 19% (2022), 16% (2023), 15% (2024).
- County ghost-share multiplier r_c ~ lognormal(0, 0.4); dose = observed 2019-21 share, standardized.
- Unmodelled heterogeneity: county-specific random trend (sd 0.05 log/yr) + monthly lognormal noise (sd 0.15).
- Treatment: beta * dose_std * post (post = Jul 2022 on). Sample Jan 2019 - Dec 2024.
"""
import sys
import numpy as np
import pandas as pd
import statsmodels.api as sm
import warnings
warnings.filterwarnings("ignore")

rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
C, T = 58, 72
months = pd.period_range("2019-01", "2024-12", freq="M")
year = np.array([m.year for m in months])
post = np.array([(m >= pd.Period("2022-07", "M")) for m in months]).astype(float)
path = {2019: .03, 2020: .10, 2021: .20, 2022: .19, 2023: .16, 2024: .15}
m_t = np.array([path[y] for y in year])
tyears = (np.arange(T) - T / 2) / 12


def shares():
    top = np.array([.174, .136, .076, .063, .052])
    rest = rng.lognormal(0, 1.3, C - 5)
    rest = rest / rest.sum() * (1 - top.sum())
    return np.concatenate([top, rest])


def one(beta, suppress, detrend=False, trend_sd=0.05):
    s = shares() * 4500
    r = rng.lognormal(0, 0.4, C)
    trend = rng.normal(0, trend_sd, C)
    true_dose = (r - r.mean()) / r.std()
    rows = []
    for c in range(C):
        S = rng.poisson(s[c], T) + 1
        mu = S * m_t * r[c] * np.exp(beta * true_dose[c] * post + trend[c] * tyears
                                     + rng.normal(0, 0.15, T))
        mu = np.minimum(mu, S * 0.95)
        G = rng.poisson(mu)
        rows.append(pd.DataFrame({"c": c, "t": np.arange(T), "S": S, "G": G, "post": post}))
    d = pd.concat(rows)
    pre = d[d.t < 36].groupby("c")[["G", "S"]].sum()
    dose = pre.G / pre.S
    d["dose"] = d.c.map((dose - dose.mean()) / dose.std())
    if suppress:
        d = d[d.G >= 10]
    d["x"] = d.dose * d.post
    X = pd.get_dummies(d[["c", "t"]].astype(str), drop_first=True).astype(float)
    X.insert(0, "x", d.x.values)
    if detrend:
        pre_t = d.t.values / 12.0  # county-specific linear trends
        for c in sorted(d.c.unique())[1:]:
            X[f"tr{c}"] = ((d.c.values == c) * pre_t)
    X = sm.add_constant(X)
    fit = sm.GLM(d.G.values, X.values, family=sm.families.Poisson(),
                 offset=np.log(d.S.values)).fit(cov_type="cluster",
                                                cov_kwds={"groups": d.c.values})
    return fit.params[1], fit.bse[1], len(d)


