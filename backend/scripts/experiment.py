"""Scratch experiments: measure OOS accuracy under different configs to find
what genuinely raises it. Reuses the eval harness's cached data."""
import sys, statistics
import numpy as np
sys.path.insert(0, "/Users/linus/bloomber/backend")
from app.providers import predictor as P
import scripts.eval_predictor as E

def hc_acc(sig, fwd, q):
    mask = ~np.isnan(sig) & ~np.isnan(fwd)
    s, fr = sig[mask], fwd[mask]
    if len(s) < 60: return None, 0
    correct = np.sign(s) == np.sign(fr)
    thr = np.quantile(np.abs(s), 1 - q)
    hc = np.abs(s) >= thr
    return (float(correct[hc].mean()*100) if hc.sum() else None), int(hc.sum())

def ensemble_signal(feats, close, horizons):
    """Average z-scored OOS signals across horizons (longest fwd defines fwd)."""
    sigs = []
    longest = max(horizons)
    fwd_ref = None
    for h in horizons:
        ev = P._walk_forward(feats, close, h)
        if not ev: continue
        s = ev["oos_signal"]
        sd = np.nanstd(s); s = s / (sd if sd else 1)
        sigs.append(s)
        if h == longest: fwd_ref = ev["fwd"]
    if not sigs or fwd_ref is None: return None, None
    return np.nanmean(np.column_stack(sigs), axis=1), fwd_ref

def run():
    configs = {}
    for sym in E.BASKET:
        d = E._load(sym)
        if d is None: continue
        idx, close, vol = d
        bench = E._aligned_bench(idx)
        if np.isnan(bench).mean() > 0.1: bench = None
        feats = P._features(close, vol, bench)
        for label, horizons in (("short", [5,10,21]), ("long",[42,63])):
            # A: best single horizon, q=20
            evs = [e for h in horizons if (e:=P._walk_forward(feats,close,h))]
            if not evs: continue
            best = max(evs, key=lambda e:e["hc_hit"])
            configs.setdefault("best_q20",[]).append(best["hc_hit"])
            # B: best single, q=10 and q=05
            for q,name in ((0.10,"best_q10"),(0.05,"best_q05")):
                a,_ = hc_acc(best["oos_signal"], best["fwd"], q)
                if a: configs.setdefault(name,[]).append(a)
            # C: ensemble across horizons, q=20 / q=10
            es, ef = ensemble_signal(feats, close, horizons)
            if es is not None:
                for q,name in ((0.20,"ens_q20"),(0.10,"ens_q10"),(0.05,"ens_q05")):
                    a,_ = hc_acc(es, ef, q)
                    if a: configs.setdefault(name,[]).append(a)
        print(".",end="",flush=True)
    print()
    for k,v in sorted(configs.items(), key=lambda kv:-statistics.mean(kv[1])):
        print(f"  {k:12s} mean={statistics.mean(v):.2f}%  n={len(v)}  >=60%:{sum(1 for a in v if a>=60)/len(v)*100:.0f}%  >=70%:{sum(1 for a in v if a>=70)/len(v)*100:.0f}%")

if __name__ == "__main__":
    run()
