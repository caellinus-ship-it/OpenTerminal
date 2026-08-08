"""Paper-trading rebalancer driven by the GBT cross-sectional model.

On each rebalance it holds the model's top-N picks (equal weight) in the Alpaca
**paper** account, applies the same portfolio-level 3% drawdown stop the user
asked for (go fully to cash on a 3% equity drawdown, re-enter when the market
turns up), and logs every decision to DuckDB so the whole history is auditable.

Paper-only: every order goes through `portfolio.submit_order`, which refuses to
run unless `alpaca_paper` is set.
"""
from __future__ import annotations

import time
import datetime as dt

import duckdb

from app.config import DATA_DIR
from app.providers import portfolio, ranker
from app.providers.universe import load_panel

_DB = DATA_DIR / "autotrader.duckdb"
_ETFS = {"SPY", "QQQ", "IWM", "DIA"}
_DD_STOP = 0.03            # portfolio-level trailing drawdown stop
_MAX_POSITIONS = 10


def _conn():
    con = duckdb.connect(str(_DB))
    con.execute("""CREATE TABLE IF NOT EXISTS decisions(
        ts DOUBLE, kind VARCHAR, symbol VARCHAR, side VARCHAR,
        notional DOUBLE, reason VARCHAR, equity DOUBLE, order_id VARCHAR)""")
    con.execute("""CREATE TABLE IF NOT EXISTS state(
        k VARCHAR PRIMARY KEY, v DOUBLE)""")
    return con


def _get_state(con, k, default):
    r = con.execute("SELECT v FROM state WHERE k=?", [k]).fetchone()
    return r[0] if r else default


def _set_state(con, k, v):
    con.execute("INSERT INTO state VALUES (?,?) ON CONFLICT (k) DO UPDATE SET v=?",
                [k, float(v), float(v)])


def _log(con, kind, symbol, side, notional, reason, equity, order_id=""):
    con.execute("INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?)",
                [time.time(), kind, symbol, side, float(notional or 0), reason,
                 float(equity or 0), order_id])


def _spy_turned_up() -> bool:
    """Re-entry trigger: SPY's most recent daily close is up vs the prior day."""
    close, _ = load_panel("10y")
    if "SPY" not in close:
        return True
    s = close["SPY"].dropna()
    return bool(len(s) >= 2 and s.iloc[-1] > s.iloc[-2])


def status() -> dict:
    con = _conn()
    rows = con.execute(
        "SELECT ts,kind,symbol,side,notional,reason,equity,order_id "
        "FROM decisions ORDER BY ts DESC LIMIT 50").fetchall()
    hwm = _get_state(con, "hwm", 0.0)
    in_market = bool(_get_state(con, "in_market", 1.0))
    con.close()
    acct = portfolio.get_account() if portfolio.available() else {}
    eq = float(acct.get("equity", 0) or 0)
    dd = (1 - eq / hwm) if hwm else 0.0
    return {
        "paper_available": portfolio.available(),
        "equity": eq, "high_water": hwm,
        "drawdown_pct": round(dd * 100, 2), "in_market": in_market,
        "dd_stop_pct": _DD_STOP * 100, "max_positions": _MAX_POSITIONS,
        "log": [{"ts": dt.datetime.fromtimestamp(r[0]).isoformat(timespec="seconds"),
                 "kind": r[1], "symbol": r[2], "side": r[3], "notional": r[4],
                 "reason": r[5], "equity": r[6], "order_id": r[7]} for r in rows],
    }


def rebalance(horizon: int = 42, max_positions: int = _MAX_POSITIONS,
              dry_run: bool = True) -> dict:
    if not portfolio.available():
        return {"error": "Alpaca paper keys not configured (.env)"}
    con = _conn()
    acct = portfolio.get_account()
    equity = float(acct.get("equity", 0) or 0)

    # --- portfolio-level drawdown stop ---
    hwm = max(_get_state(con, "hwm", equity), equity)
    _set_state(con, "hwm", hwm)
    in_market = bool(_get_state(con, "in_market", 1.0))
    drawdown = (1 - equity / hwm) if hwm else 0.0

    if in_market and drawdown >= _DD_STOP:
        _set_state(con, "in_market", 0.0)
        result = portfolio.close_all_positions() if not dry_run else {"dry_run": True}
        _log(con, "STOP", "*", "sell", 0, f"drawdown {drawdown:.1%} ≥ {_DD_STOP:.0%}", equity)
        con.close()
        return {"action": "STOP→CASH", "drawdown_pct": round(drawdown * 100, 2),
                "equity": equity, "dry_run": dry_run, "detail": result}
    if not in_market:
        if not _spy_turned_up():
            _log(con, "HOLD_CASH", "*", "", 0, "waiting for market up-day", equity)
            con.close()
            return {"action": "STAY_CASH", "reason": "market not up yet",
                    "equity": equity, "dry_run": dry_run}
        _set_state(con, "in_market", 1.0)
        _set_state(con, "hwm", equity)         # reset high-water on re-entry
        _log(con, "RESUME", "*", "buy", 0, "market turned up — re-entering", equity)

    # --- target book = model top-N (excluding benchmark ETFs) ---
    rank = ranker.model_ranking(horizon)
    target = [r["symbol"] for r in rank["longs"]
              if r["symbol"] not in _ETFS][:max_positions]
    positions = portfolio.get_positions()
    held = {(p.symbol if hasattr(p, "symbol") else p["symbol"]) for p in positions}
    sells = [s for s in held if s not in target]
    buys = [s for s in target if s not in held]
    per_name = equity / max_positions if max_positions else 0.0

    orders = []
    for s in sells:
        oid = ""
        if not dry_run:
            try:
                oid = str(portfolio.close_position(s).get("order_id", ""))
            except Exception as e:
                oid = f"err:{e}"
        _log(con, "REBALANCE", s, "sell", 0, "left target set", equity, oid)
        orders.append({"symbol": s, "side": "sell", "order_id": oid})
    for s in buys:
        oid = ""
        if not dry_run:
            try:
                oid = str(portfolio.submit_order(s, "buy", notional=round(per_name, 2)).get("id", ""))
            except Exception as e:
                oid = f"err:{e}"
        _log(con, "REBALANCE", s, "buy", per_name, "entered target set", equity, oid)
        orders.append({"symbol": s, "side": "buy", "notional": round(per_name, 2), "order_id": oid})

    con.close()
    return {
        "action": "REBALANCE", "horizon": horizon, "dry_run": dry_run,
        "equity": equity, "in_market": True,
        "target": target, "sells": sells, "buys": buys,
        "per_name_notional": round(per_name, 2), "orders": orders,
        "note": "dry_run=true plans the trades without sending them; set dry_run=false to execute on the paper account.",
    }
