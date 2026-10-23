import sys, numpy as np, sim
reps=int(sys.argv[1])
for label, kw in [("baseline", {}), ("no county trends in DGP", {"trend_sd":0.0}),
                  ("pre-trend controls", {"detrend":True}), ("suppress <10", {"suppress":True})]:
    for beta in (0.0,-0.05,-0.10,-0.15):
        args=dict(suppress=False); args.update(kw)
        res=np.array([sim.one(beta, **args) for _ in range(reps)])
        print(f"{label:24s} beta={beta:+.2f} est={res[:,0].mean():+.3f} se={res[:,1].mean():.3f} sd_est={res[:,0].std():.3f} reject={np.mean(np.abs(res[:,0]/res[:,1])>1.96):.2f} n={res[:,2].mean():.0f}", flush=True)
