"""Domain objects for the portfolio tracker.

Money and quantities use Decimal so that values like 0.1 + 0.2 stay exact,
which matters for financial data.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass(frozen=True)
class Transaction:
    id: int
    portfolio_id: int
    symbol: str
    side: Side
    quantity: Decimal
    price: Decimal
    trade_date: date


@dataclass
class Position:
    """A running position in one symbol, using the average-cost method."""

    symbol: str
    quantity: Decimal = Decimal("0")
    cost_basis: Decimal = Decimal("0")
    realized_pnl: Decimal = Decimal("0")

    @property
    def average_cost(self) -> Decimal:
        if self.quantity == 0:
            return Decimal("0")
        return self.cost_basis / self.quantity

    def buy(self, quantity: Decimal, price: Decimal) -> None:
        self.quantity += quantity
        self.cost_basis += quantity * price

    def sell(self, quantity: Decimal, price: Decimal) -> None:
        if quantity > self.quantity:
            raise InsufficientQuantityError(self.symbol, self.quantity, quantity)
        avg = self.average_cost
        self.realized_pnl += (price - avg) * quantity
        self.cost_basis -= avg * quantity
        self.quantity -= quantity
        if self.quantity == 0:
            self.cost_basis = Decimal("0")


@dataclass
class Holding:
    symbol: str
    quantity: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    price: Decimal | None
    market_value: Decimal | None
    unrealized_pnl: Decimal | None
    weight: Decimal | None = None


@dataclass
class Summary:
    portfolio_id: int
    total_cost_basis: Decimal
    total_market_value: Decimal
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    missing_prices: list[str] = field(default_factory=list)


class InsufficientQuantityError(ValueError):
    def __init__(self, symbol: str, held: Decimal, requested: Decimal):
        super().__init__(f"Cannot sell {requested} {symbol}: only {held} held")
        self.symbol = symbol
