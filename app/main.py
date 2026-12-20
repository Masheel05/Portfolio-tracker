"""REST API for the portfolio tracker.

Run with:  uvicorn app.main:app --reload
Docs at:   http://127.0.0.1:8000/docs
"""
import os
import sqlite3
from dataclasses import asdict
from datetime import date
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from .models import InsufficientQuantityError, Side
from .repository import Repository
from .service import PortfolioNotFoundError, PortfolioService

app = FastAPI(title="Portfolio Tracker API", version="1.0.0")
_repo = Repository(os.environ.get("PORTFOLIO_DB", "portfolio.db"))


def get_service() -> PortfolioService:
    return PortfolioService(_repo)


# Request bodies (validated by Pydantic)
class PortfolioIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class TradeIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=10, pattern=r"^[A-Za-z.\-]+$")
    side: Side
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(gt=0)
    trade_date: date


class PriceIn(BaseModel):
    price: Decimal = Field(gt=0)


def _out(obj):
    """Serialize a dataclass, sending money as exact strings (e.g. "780.00"), never floats."""
    def conv(v):
        if isinstance(v, Decimal):
            return str(v)
        if isinstance(v, list):
            return [conv(x) for x in v]
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        return v
    return conv(asdict(obj))


def _not_found(portfolio_id: int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"Portfolio {portfolio_id} not found")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/portfolios", status_code=status.HTTP_201_CREATED)
def create_portfolio(body: PortfolioIn, svc: PortfolioService = Depends(get_service)):
    try:
        return svc.repo.create_portfolio(body.name)
    except sqlite3.IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "A portfolio with that name already exists")


@app.get("/portfolios")
def list_portfolios(svc: PortfolioService = Depends(get_service)):
    return svc.repo.list_portfolios()


@app.delete("/portfolios/{portfolio_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio(portfolio_id: int, svc: PortfolioService = Depends(get_service)):
    if not svc.repo.delete_portfolio(portfolio_id):
        raise _not_found(portfolio_id)


@app.post("/portfolios/{portfolio_id}/transactions", status_code=status.HTTP_201_CREATED)
def add_trade(portfolio_id: int, body: TradeIn, svc: PortfolioService = Depends(get_service)):
    try:
        tx = svc.record_trade(portfolio_id, body.symbol, body.side, body.quantity, body.price, body.trade_date)
    except PortfolioNotFoundError:
        raise _not_found(portfolio_id)
    except InsufficientQuantityError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e))
    return _out(tx)


@app.get("/portfolios/{portfolio_id}/transactions")
def list_trades(portfolio_id: int, svc: PortfolioService = Depends(get_service)):
    if svc.repo.get_portfolio(portfolio_id) is None:
        raise _not_found(portfolio_id)
    return [_out(t) for t in svc.repo.list_transactions(portfolio_id)]


@app.put("/prices/{symbol}")
def set_price(symbol: str, body: PriceIn, svc: PortfolioService = Depends(get_service)):
    svc.repo.set_price(symbol.upper(), body.price)
    return {"symbol": symbol.upper(), "price": str(body.price)}


@app.get("/portfolios/{portfolio_id}/holdings")
def holdings(portfolio_id: int, svc: PortfolioService = Depends(get_service)):
    try:
        return [_out(h) for h in svc.holdings(portfolio_id)]
    except PortfolioNotFoundError:
        raise _not_found(portfolio_id)


@app.get("/portfolios/{portfolio_id}/summary")
def summary(portfolio_id: int, svc: PortfolioService = Depends(get_service)):
    try:
        return _out(svc.summary(portfolio_id))
    except PortfolioNotFoundError:
        raise _not_found(portfolio_id)
