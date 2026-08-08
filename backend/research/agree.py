import numpy as np
from app.providers import audit
from research.run_audit import UNIVERSE
np.seterr(all="ignore")

H = [5, 21, 63]
# collect per (symbol,date) the signal at each horizon + the 21d forward outcome
by_key = {}
for sym in UNIVERSE:
    per_h = {}
    for h in H:
        a = audit.audit_symbol(sym, h, drop=["vol"])
        if "error" in a: per_h = {}; break
        per_h[h] = {e["date"]: e for e in a["events"]}
    if not per_h: continue
    common = set(per_h[H[0]])
    for h in H[1:]: common &= set(per_h[h])
    for d in common:
        sigs = {h: per_h[h][d]["signal"] for h in H}
        outcome21 = per_h[21][d]
        by_key[(sym, d)] = (sigs, outcome21)

rows = list(by_key.values())
print(f"aligned points: {len(rows)}")

def acc(filter_fn, label):
    sel = [(s, o) for s, o in rows if filter_fn(s)]
    if not sel:
        print(f"  {label}: no points"); return
    c = np.mean([o["correct"] for s, o in sel]) * 100
    print(f"  {label}: n={len(sel):>5}  acc={c:.1f}%")

# baseline 21d
acc(lambda s: True, "all (21d)")
# all three horizons agree in sign
agree = lambda s: (np.sign(s[5])==np.sign(s[21])==np.sign(s[63]))
acc(agree, "3-horizon sign agreement")
# agreement + 21d in strong tier
absvals = np.array([abs(s[21]) for s, o in rows])
for q in (0.10, 0.05, 0.02):
    thr = np.quantile(absvals, 1-q)
    acc(lambda s: agree(s) and abs(s[21])>=thr, f"agreement + 21d top {int(q*100)}%")
