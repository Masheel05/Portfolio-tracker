import pytest
from fastapi.testclient import TestClient

from app import main
from app.repository import Repository


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "_repo", Repository(":memory:"))
    return TestClient(main.app)


def make_portfolio(client, name="Core"):
    r = client.post("/portfolios", json={"name": name})
    assert r.status_code == 201
    return r.json()["id"]


def trade(client, pid, side, qty, price, day="2026-01-02", symbol="AAPL"):
    return client.post(f"/portfolios/{pid}/transactions", json={
        "symbol": symbol, "side": side, "quantity": qty, "price": price, "trade_date": day})


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_full_flow(client):
    pid = make_portfolio(client)
    assert trade(client, pid, "BUY", "10", "100").status_code == 201
    assert trade(client, pid, "SELL", "4", "120", "2026-02-01").status_code == 201
    assert client.put("/prices/aapl", json={"price": "130"}).status_code == 200

    holdings = client.get(f"/portfolios/{pid}/holdings").json()
    assert holdings[0]["symbol"] == "AAPL"
    assert holdings[0]["quantity"] == "6"
    assert holdings[0]["market_value"] == "780.00"

    s = client.get(f"/portfolios/{pid}/summary").json()
    assert s["realized_pnl"] == "80.00"
    assert s["unrealized_pnl"] == "180.00"


def test_duplicate_name_conflict(client):
    make_portfolio(client, "Dup")
    assert client.post("/portfolios", json={"name": "Dup"}).status_code == 409


def test_oversell_returns_422(client):
    pid = make_portfolio(client)
    trade(client, pid, "BUY", "1", "100")
    r = trade(client, pid, "SELL", "2", "100")
    assert r.status_code == 422
    assert "only 1 held" in r.json()["detail"]


def test_validation_rejects_negative_price(client):
    pid = make_portfolio(client)
    assert trade(client, pid, "BUY", "1", "-5").status_code == 422


def test_missing_portfolio_404(client):
    assert client.get("/portfolios/42/summary").status_code == 404
    assert trade(client, 42, "BUY", "1", "1").status_code == 404


def test_delete_portfolio(client):
    pid = make_portfolio(client)
    assert client.delete(f"/portfolios/{pid}").status_code == 204
    assert client.get(f"/portfolios/{pid}/holdings").status_code == 404
