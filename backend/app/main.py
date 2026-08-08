"""OpenTerminal backend — FastAPI app.

Launched as an Electron sidecar (see electron/main.js) or run standalone:
    uvicorn app.main:app --port 8717
"""
from __future__ import annotations

import asyncio
import contextlib

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import (equities, crypto, macro, news, portfolio, system,
                         fundamentals, forex, options, filings, alerts, screener,
                         backtest, predictor, calendar, risk, sectors, correlation,
                         compare, seasonality, dividends, insiders, funding,
                         strategy, analysts, search, company, markets, audit,
                         ranker, predict2, autotrader, copilot)
from app.realtime.crypto_ws import hub
from app.realtime.trades_ws import crypto_trades, equity_trades, order_flow
from app.realtime.orderbook_ws import hub as book_hub
from app.alerts.engine import engine as alert_engine

_S = get_settings()

app = FastAPI(title="OpenTerminal", version="0.1.0")

# Frontend runs on Vite dev server / Electron file:// — allow local origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # single-user, localhost only
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (system, equities, crypto, macro, news, portfolio,
          fundamentals, forex, options, filings, alerts, screener, backtest,
          predictor, calendar, risk, sectors, correlation, compare, seasonality,
          dividends, insiders, funding, strategy, analysts, search,
          company, markets, audit, ranker, predict2, autotrader, copilot):
    app.include_router(r.router)


@app.on_event("startup")
async def _start_engines() -> None:
    alert_engine.start()


@app.get("/")
def root():
    return {"service": "OpenTerminal", "docs": "/docs", "health": "/api/system/health"}


@app.websocket("/ws/crypto")
async def ws_crypto(ws: WebSocket):
    """Client sends {"symbols": ["BTC","ETH-USD"]}; receives live ticker frames."""
    await ws.accept()
    q: asyncio.Queue | None = None
    try:
        init = await ws.receive_json()
        symbols = init.get("symbols", ["BTC-USD"])
        q = await hub.subscribe(symbols)
        while True:
            payload = await q.get()
            await ws.send_json(payload)
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        if q is not None:
            await hub.unsubscribe(q)


@app.websocket("/ws/orderflow")
async def ws_orderflow(ws: WebSocket):
    """Live order-flow for crypto products. Client sends {"symbols":[...]};
    receives new resting limit orders as they happen."""
    await ws.accept()
    q = None
    try:
        init = await ws.receive_json()
        syms = init.get("symbols", [])
        if syms:
            q = await order_flow.subscribe(syms)
            while True:
                await ws.send_json(await q.get())
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        if q is not None:
            await order_flow.unsubscribe(q)


@app.websocket("/ws/orderbook")
async def ws_orderbook(ws: WebSocket):
    """Live streaming crypto order book. Client sends {"symbol":"BTC-USD"};
    receives continuous top-of-book depth snapshots as the book changes."""
    await ws.accept()
    product = q = None
    try:
        init = await ws.receive_json()
        product, q = await book_hub.subscribe(init.get("symbol", "BTC-USD"))
        while True:
            await ws.send_json(await q.get())
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        if q is not None:
            await book_hub.unsubscribe(product, q)


@app.websocket("/ws/tape")
async def ws_tape(ws: WebSocket):
    """Merged live trade tape. Client sends {"crypto":[...], "equity":[...]};
    receives trade frames {asset, symbol, side, price, size, time}."""
    await ws.accept()
    cq = eq = None
    try:
        init = await ws.receive_json()
        cprods = init.get("crypto", [])
        esyms = init.get("equity", [])
        if cprods:
            cq = await crypto_trades.subscribe(cprods)
        if esyms:
            eq = await equity_trades.subscribe(esyms)

        async def pump(q):
            while True:
                await ws.send_json(await q.get())

        tasks = [asyncio.create_task(pump(q)) for q in (cq, eq) if q is not None]
        if tasks:
            await asyncio.gather(*tasks)
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        if cq is not None:
            await crypto_trades.unsubscribe(cq)
        if eq is not None:
            await equity_trades.unsubscribe(eq)


@app.websocket("/ws/alerts")
async def ws_alerts(ws: WebSocket):
    """Pushes a frame each time a price alert fires -> frontend desktop notification."""
    await ws.accept()
    q = alert_engine.subscribe()
    try:
        while True:
            event = await q.get()
            await ws.send_json(event)
    except WebSocketDisconnect:
        pass
    except Exception:
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        alert_engine.unsubscribe(q)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host=_S.host, port=_S.port, reload=False)
