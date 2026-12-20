from datetime import date
from decimal import Decimal as D

import pytest

from app.models import InsufficientQuantityError, Position, Side
from app.repository import Repository
from app.service import PortfolioNotFoundError, PortfolioService


@pytest.fixture
def svc():
    return PortfolioService(Repository(":memory:"))


@pytest.fixture
def pid(svc):
    return svc.repo.create_portfolio("Growth")["id"]


def test_average_cost_across_two_buys():
    pos = Position("AAPL")
    pos.buy(D("10"), D("100"))
    pos.buy(D("10"), D("120"))
    assert pos.average_cost == D("110")


def test_sell_books_realized_pnl_and_keeps_average_cost():
    pos = Position("AAPL")
    pos.buy(D("10"), D("100"))
    pos.sell(D("4"), D("130"))
    assert pos.realized_pnl == D("120")
    assert pos.quantity == D("6")
    assert pos.average_cost == D("100")


def test_cannot_sell_more_than_held():
    pos = Position("AAPL")
    pos.buy(D("5"), D("100"))
    with pytest.raises(InsufficientQuantityError):
        pos.sell(D("6"), D("100"))


def test_decimal_math_is_exact():
    pos = Position("X")
    pos.buy(D("0.1"), D("1"))
    pos.buy(D("0.2"), D("1"))
    assert pos.quantity == D("0.3")


def test_holdings_with_prices_and_weights(svc, pid):
    svc.record_trade(pid, "aapl", Side.BUY, D("10"), D("100"), date(2026, 1, 2))
    svc.record_trade(pid, "MSFT", Side.BUY, D("5"), D("200"), date(2026, 1, 3))
    svc.repo.set_price("AAPL", D("150"))
    svc.repo.set_price("MSFT", D("300"))
    h = {x.symbol: x for x in svc.holdings(pid)}
    assert h["AAPL"].market_value == D("1500.00")
    assert h["AAPL"].unrealized_pnl == D("500.00")
    assert h["AAPL"].weight == D("50.00")
    assert h["MSFT"].weight == D("50.00")


def test_summary_reports_missing_prices(svc, pid):
    svc.record_trade(pid, "AAPL", Side.BUY, D("10"), D("100"), date(2026, 1, 2))
    svc.record_trade(pid, "NVDA", Side.BUY, D("2"), D("500"), date(2026, 1, 2))
    svc.repo.set_price("AAPL", D("110"))
    s = svc.summary(pid)
    assert s.total_cost_basis == D("2000.00")
    assert s.total_market_value == D("1100.00")
    assert s.unrealized_pnl == D("100.00")
    assert s.missing_prices == ["NVDA"]


def test_backdated_sell_before_buy_is_rejected(svc, pid):
    svc.record_trade(pid, "AAPL", Side.BUY, D("10"), D("100"), date(2026, 3, 1))
    with pytest.raises(InsufficientQuantityError):
        svc.record_trade(pid, "AAPL", Side.SELL, D("5"), D("100"), date(2026, 2, 1))
    assert len(svc.repo.list_transactions(pid)) == 1


def test_closed_position_is_hidden_but_realized_pnl_kept(svc, pid):
    svc.record_trade(pid, "AAPL", Side.BUY, D("10"), D("100"), date(2026, 1, 1))
    svc.record_trade(pid, "AAPL", Side.SELL, D("10"), D("90"), date(2026, 1, 5))
    assert svc.holdings(pid) == []
    assert svc.summary(pid).realized_pnl == D("-100.00")


def test_unknown_portfolio(svc):
    with pytest.raises(PortfolioNotFoundError):
        svc.holdings(999)
