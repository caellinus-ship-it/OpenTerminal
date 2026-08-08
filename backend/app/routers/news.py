from fastapi import APIRouter, HTTPException

from app.providers import news

router = APIRouter(prefix="/api/news", tags=["news"])


@router.get("")
def feed(limit: int = 120, category: str | None = None):
    try:
        return news.get_news(limit=limit, category=category)
    except Exception as e:
        raise HTTPException(502, f"news failed: {e}")


@router.get("/categories")
def categories():
    return news.categories()


@router.get("/sentiment/{symbol}")
def symbol_sentiment(symbol: str):
    try:
        return news.symbol_sentiment(symbol)
    except Exception as e:
        raise HTTPException(502, f"sentiment failed: {e}")
