"""Central configuration. Reads secrets from the local .env only — never hardcoded."""
from __future__ import annotations

from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

# .env lives at the repo root (one level above backend/)
REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = REPO_ROOT / ".env"
DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_PATH), env_file_encoding="utf-8", extra="ignore"
    )

    # ─── Alpaca (paper) ───
    alpaca_api_key: str | None = None
    alpaca_secret_key: str | None = None
    alpaca_paper: bool = True
    alpaca_base_url: str = "https://paper-api.alpaca.markets"
    alpaca_data_url: str = "https://data.alpaca.markets"

    # ─── Optional free keys ───
    fred_api_key: str | None = None
    finnhub_api_key: str | None = None
    tiingo_api_key: str | None = None
    alphavantage_api_key: str | None = None
    anthropic_api_key: str | None = None   # AI copilot panel

    # ─── App ───
    host: str = "127.0.0.1"
    port: int = 8717
    cache_ttl_quote: int = 10          # seconds
    cache_ttl_bars_intraday: int = 60
    cache_ttl_bars_daily: int = 3600
    cache_ttl_fundamentals: int = 86400

    @property
    def has_alpaca(self) -> bool:
        return bool(self.alpaca_api_key and self.alpaca_secret_key)

    def configured_keys(self) -> dict[str, bool]:
        """Which providers are usable — drives graying-out of panels in the UI."""
        return {
            "alpaca": self.has_alpaca,
            "fred": bool(self.fred_api_key),
            "finnhub": bool(self.finnhub_api_key),
            "tiingo": bool(self.tiingo_api_key),
            "anthropic": bool(self.anthropic_api_key),
            "alphavantage": bool(self.alphavantage_api_key),
            "yfinance": True,   # no key required
            "coinbase": True,
            "sec": True,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
