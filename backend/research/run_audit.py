"""Run the predictor signal-audit + iteration engine on a real universe.

Usage:
  .venv/bin/python -m research.run_audit single AAPL 21
  .venv/bin/python -m research.run_audit iterate 21 80
"""
import sys
import numpy as np

from app.providers import audit

UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AMD", "AVGO",
    "JPM", "BAC", "WMT", "COST", "XOM", "CVX", "JNJ", "UNH", "PG", "KO",
    "HD", "DIS", "NFLX", "CRM", "ORCL", "INTC", "QCOM", "CSCO", "PFE",
    "SPY", "QQQ",
]


def single(sym, horizon):
    a = audit.audit_symbol(sym, horizon)
    if "error" in a:
        print(f"{sym}: {a['error']}"); return
    print(f"\n=== {sym}  horizon={horizon}d  =================================")
    print(f"OOS directional calls: {a['n_events']}   "
          f"all-signal accuracy: {a['base_accuracy_pct']}%")
    tiers = audit.tier_curve(a["events"])
    print("\nAccuracy vs selectivity (act only on strongest X% of signals):")
    for t in tiers:
        print(f"   top {t['top_pct']:>3}%  n={t['n']:>4}   acc={t['accuracy_pct']}%")
    # a few example UP calls and what happened
    ups = [e for e in a["events"] if e["direction"] == "UP"]
    ups.sort(key=lambda e: -abs(e["signal"]))
    print("\nStrongest 8 UP calls and their actual forward return:")
    for e in ups[:8]:
        mark = "✓" if e["correct"] else "✗"
        top = sorted(e["contrib"].items(), key=lambda kv: -abs(kv[1]))[:3]
        drivers = ", ".join(f"{k}{'+' if v>0 else ''}{v:.2f}" for k, v in top)
        print(f"   {e['date']}  sig={e['signal']:+.2f}  fwd={e['fwd_return']*100:+5.1f}%  "
              f"{mark}   drivers: {drivers}")
    at = audit.attribution(a["events"], a["names"])
    if at:
        print("\nWhy right vs wrong — net_help per signal "
              "(toward correct minus toward wrong, OOS):")
        for k, v in list(at.items())[:5]:
            print(f"   {k:<10} net_help={v['net_help']:+.3f}   "
                  f"(correct {v['in_correct']:+.3f} / wrong {v['in_wrong']:+.3f})")
        print("   ...")
        for k, v in list(at.items())[-3:]:
            flag = "  <-- MISLEADING" if v["net_help"] < 0 else ""
            print(f"   {k:<10} net_help={v['net_help']:+.3f}{flag}")


def iterate(horizon, target):
    print(f"\n### Iterating on {len(UNIVERSE)} names, horizon={horizon}d, "
          f"target={target}% ###")
    res = audit.iterate(UNIVERSE, horizon=horizon, target=target)
    for r in res["rounds"]:
        print(f"\n-- round {r['round']}  events={r['n_events']}  "
              f"dropped={r['dropped_so_far']}")
        for t in r["tiers"]:
            star = "  <== TARGET" if (r["target_tier"] and
                                      t["top_pct"] == r["target_tier"]["top_pct"]) else ""
            print(f"     top {t['top_pct']:>3}%  n={t['n']:>5}  acc={t['accuracy_pct']}%{star}")
        if "action" in r:
            print(f"     action: {r['action']}")
    print("\n=== FINAL ===")
    print(f"dropped features: {res['dropped_features']}")
    for t in res["final_tiers"]:
        print(f"   top {t['top_pct']:>3}%  n={t['n']:>5}  acc={t['accuracy_pct']}%")
    print(f"\nVERDICT: {res['verdict']}")


if __name__ == "__main__":
    np.seterr(all="ignore")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "iterate"
    if cmd == "single":
        single(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 21)
    else:
        iterate(int(sys.argv[2]) if len(sys.argv) > 2 else 21,
                float(sys.argv[3]) if len(sys.argv) > 3 else 80.0)
