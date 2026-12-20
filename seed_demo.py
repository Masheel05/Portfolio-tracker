"""Load a sample portfolio into a running API so you can try it out.

1. Start the server:   uvicorn app.main:app --reload
2. In a new terminal:  python seed_demo.py
3. Open:               http://127.0.0.1:8000/docs
"""
import httpx

BASE = "http://127.0.0.1:8000"

with httpx.Client(base_url=BASE) as c:
    pid = c.post("/portfolios", json={"name": "Demo Growth"}).json()["id"]
    trades = [
        ("AAPL", "BUY", "20", "185.50", "2026-01-05"),
        ("MSFT", "BUY", "10", "410.00", "2026-01-12"),
        ("NVDA", "BUY", "15", "130.25", "2026-02-03"),
        ("AAPL", "SELL", "5", "201.00", "2026-03-15"),
        ("VOO", "BUY", "8", "520.00", "2026-04-01"),
    ]
    for sym, side, qty, price, day in trades:
        c.post(f"/portfolios/{pid}/transactions",
               json={"symbol": sym, "side": side, "quantity": qty, "price": price, "trade_date": day})
    for sym, price in {"AAPL": "210.40", "MSFT": "432.10", "NVDA": "142.80", "VOO": "548.30"}.items():
        c.put(f"/prices/{sym}", json={"price": price})

    print("Holdings:")
    for h in c.get(f"/portfolios/{pid}/holdings").json():
        print(f"  {h['symbol']:5} qty {h['quantity']:>4}  value ${h['market_value']:>10}  "
              f"P&L ${h['unrealized_pnl']:>8}  weight {h['weight']}%")
    print("Summary:", c.get(f"/portfolios/{pid}/summary").json())
