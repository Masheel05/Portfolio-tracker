# Portfolio Tracker API

![CI](https://github.com/Masheel05/Portfolio-tracker/actions/workflows/ci.yml/badge.svg)

A REST API for tracking investment portfolios. Record buy and sell trades, set market prices, and get back each holding's average cost, market value, unrealized and realized profit/loss, and portfolio weight.

Built with **Python, FastAPI, and SQLite**, with automated tests run on every push by **GitHub Actions**.

## Features

- **REST endpoints** for portfolios, trades, prices, holdings, and summaries, with auto-generated interactive docs at `/docs`
- **Average-cost accounting**: realized P&L on sells, unrealized P&L on open positions, and allocation weights
- **Exact money math** with Python `Decimal`, stored as text in SQL and returned as strings, so values never pick up float rounding errors
- **Data integrity checks**: a sell larger than the position is rejected, including back-dated sells that would make history go negative. Bad input (negative prices, bad symbols) returns `422`, and duplicate names return `409`
- **Layered design**: `models` (domain classes) → `repository` (all SQL) → `service` (business logic) → `main` (HTTP layer)

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try every endpoint in the browser. To load sample data, run `python seed_demo.py` in a second terminal.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/portfolios` | Create a portfolio |
| GET | `/portfolios` | List portfolios |
| DELETE | `/portfolios/{id}` | Delete a portfolio and its trades |
| POST | `/portfolios/{id}/transactions` | Record a BUY or SELL |
| GET | `/portfolios/{id}/transactions` | Trade history |
| PUT | `/prices/{symbol}` | Set the latest price for a symbol |
| GET | `/portfolios/{id}/holdings` | Positions with cost, value, P&L, weight |
| GET | `/portfolios/{id}/summary` | Portfolio totals |

Example trade:

```json
POST /portfolios/1/transactions
{"symbol": "AAPL", "side": "BUY", "quantity": "10", "price": "185.50", "trade_date": "2026-01-05"}
```

## Tests

```bash
pytest -v
```

16 tests cover the accounting rules (average cost, realized P&L, oversell protection, exact decimals) and the API (status codes, validation, the full request flow).

## Ideas for next steps

- Pull live prices from a market-data API
- Add time-weighted return over a date range
- Swap SQLite for MySQL or PostgreSQL
