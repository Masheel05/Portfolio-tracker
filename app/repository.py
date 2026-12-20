"""SQLite data access. All SQL lives here, so the rest of the app never touches the database directly."""
import sqlite3
from datetime import date
from decimal import Decimal

from .models import Side, Transaction

SCHEMA = """
CREATE TABLE IF NOT EXISTS portfolios (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS transactions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio_id INTEGER NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
    symbol       TEXT NOT NULL,
    side         TEXT NOT NULL CHECK (side IN ('BUY', 'SELL')),
    quantity     TEXT NOT NULL,
    price        TEXT NOT NULL,
    trade_date   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tx_portfolio ON transactions(portfolio_id, trade_date, id);
CREATE TABLE IF NOT EXISTS prices (
    symbol TEXT PRIMARY KEY,
    price  TEXT NOT NULL
);
"""


class Repository:
    def __init__(self, path: str = "portfolio.db"):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    # Portfolios
    def create_portfolio(self, name: str) -> dict:
        with self.conn:
            cur = self.conn.execute("INSERT INTO portfolios (name) VALUES (?)", (name,))
        return {"id": cur.lastrowid, "name": name}

    def get_portfolio(self, portfolio_id: int) -> dict | None:
        row = self.conn.execute("SELECT id, name FROM portfolios WHERE id = ?", (portfolio_id,)).fetchone()
        return dict(row) if row else None

    def list_portfolios(self) -> list[dict]:
        return [dict(r) for r in self.conn.execute("SELECT id, name FROM portfolios ORDER BY id")]

    def delete_portfolio(self, portfolio_id: int) -> bool:
        with self.conn:
            cur = self.conn.execute("DELETE FROM portfolios WHERE id = ?", (portfolio_id,))
        return cur.rowcount > 0

    # Transactions
    def add_transaction(self, portfolio_id: int, symbol: str, side: Side,
                        quantity: Decimal, price: Decimal, trade_date: date) -> Transaction:
        with self.conn:
            cur = self.conn.execute(
                "INSERT INTO transactions (portfolio_id, symbol, side, quantity, price, trade_date) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (portfolio_id, symbol, side.value, str(quantity), str(price), trade_date.isoformat()),
            )
        return Transaction(cur.lastrowid, portfolio_id, symbol, side, quantity, price, trade_date)

    def list_transactions(self, portfolio_id: int) -> list[Transaction]:
        rows = self.conn.execute(
            "SELECT * FROM transactions WHERE portfolio_id = ? ORDER BY trade_date, id", (portfolio_id,)
        )
        return [
            Transaction(r["id"], r["portfolio_id"], r["symbol"], Side(r["side"]),
                        Decimal(r["quantity"]), Decimal(r["price"]), date.fromisoformat(r["trade_date"]))
            for r in rows
        ]

    # Prices
    def set_price(self, symbol: str, price: Decimal) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO prices (symbol, price) VALUES (?, ?) "
                "ON CONFLICT(symbol) DO UPDATE SET price = excluded.price",
                (symbol, str(price)),
            )

    def get_prices(self) -> dict[str, Decimal]:
        return {r["symbol"]: Decimal(r["price"]) for r in self.conn.execute("SELECT symbol, price FROM prices")}
