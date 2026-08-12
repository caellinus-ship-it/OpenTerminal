"""Your book vs. the model's book.

The Ranker panel tells you what the model likes. This tells you where YOUR
positions disagree with it — the question you actually act on, and the one the
terminal couldn't answer before.

Three reads:
  • held-and-disliked — positions sitting in the model's bottom quintile
  • model longs you don't own — its top picks missing from your book
  • agreement rate — how much of your capital the model would actually hold

Read-only: it reports disagreement, it never places an order. OpenTerminal has
no execution path at all — sizing and execution are the user's job, in their
broker.

NOT included: drift in a position's model percentile since you entered it.
Alpaca's positions payload carries no entry timestamp, so that would mean
joining order history and re-scoring the model as of each fill date. Left out
rather than approximated — a drift number computed off the wrong date is worse
than no drift number.
"""
from __future__ import annotations

from app.cache.store import memory
from app.providers import portfolio, ranker

# The model's own bucket boundaries (see ranker.model_ranking): top quintile is
# LONG, bottom quintile SHORT. Reused here so the two panels never disagree.
_LONG_PCT = 80.0
_SHORT_PCT = 20.0


def model_diff(horizon: int = 42, engine: str = "linear",
               neutralize: bool = True) -> dict:
    """Join the live paper book against the model's current ranking."""
    def produce() -> dict:
        if not portfolio.available():
            return {"error": "Alpaca paper keys not configured (.env)"}

        positions = portfolio.get_positions()
        rank = ranker.model_ranking(horizon, engine=engine, neutralize=neutralize)
        if rank.get("error"):
            return {"error": rank["error"]}

        by_symbol = {r["symbol"]: r for r in rank.get("all", [])}

        held, unrated = [], []
        for p in positions:
            sym = p.symbol if hasattr(p, "symbol") else p["symbol"]
            mv = float(getattr(p, "market_value", 0) or 0)
            pl = float(getattr(p, "unrealized_pl_pct", 0) or 0)
            row = by_symbol.get(sym)
            if row is None:
                # Crypto, ETFs and anything outside the equity research universe
                # genuinely has no model opinion — don't imply one.
                unrated.append({"symbol": sym, "market_value": mv,
                                "unrealized_pl_pct": pl})
                continue
            pct = row["percentile"]
            held.append({
                "symbol": sym, "market_value": mv, "unrealized_pl_pct": pl,
                "percentile": pct,
                "model_score": row["model_score"],
                "expected_edge_pct": row["expected_edge_pct"],
                "bucket": row["bucket"],
                "verdict": ("model would short" if pct <= _SHORT_PCT
                            else "model would hold" if pct >= _LONG_PCT
                            else "model is neutral"),
            })

        held.sort(key=lambda r: r["percentile"])          # worst disagreement first
        disliked = [r for r in held if r["percentile"] <= _SHORT_PCT]
        liked = [r for r in held if r["percentile"] >= _LONG_PCT]

        held_syms = {r["symbol"] for r in held}
        missing = [r for r in rank.get("longs", []) if r["symbol"] not in held_syms]

        rated_mv = sum(abs(r["market_value"]) for r in held) or 1.0
        agree_mv = sum(abs(r["market_value"]) for r in liked)
        disagree_mv = sum(abs(r["market_value"]) for r in disliked)

        return {
            "as_of": rank.get("as_of"), "horizon": horizon,
            "engine": rank.get("engine"), "model": rank.get("model"),
            "universe_size": rank.get("universe_size"),
            "n_positions": len(positions),
            "n_rated": len(held), "n_unrated": len(unrated),
            "n_disliked": len(disliked), "n_liked": len(liked),
            "pct_capital_model_likes": round(agree_mv / rated_mv * 100, 1),
            "pct_capital_model_dislikes": round(disagree_mv / rated_mv * 100, 1),
            "held": held, "disliked": disliked,
            "missing_longs": missing[:10], "unrated": unrated,
            "mean_rank_ic": rank.get("mean_rank_ic"),
            "dsr_significant": rank.get("dsr_significant"),
            "disclaimer": (
                "Disagreement is not a trade signal. The model's edge is small "
                f"(rank IC {rank.get('mean_rank_ic')}) and its long-short alpha "
                "does not pass the Deflated-Sharpe gate, so a low percentile "
                "means the model has no reason to own it — not that it will "
                "fall. Positions outside the ~"
                f"{rank.get('universe_size')}-name equity universe (crypto, "
                "ETFs) are listed separately as unrated, not as disagreement."
            ),
        }

    return memory.cached(f"bookdiff:{horizon}:{engine}:{neutralize}", 300, produce)
