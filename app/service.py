"""Business logic: turns a list of transactions into positions, holdings and a summary."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .models import Holding, Position, Side, Summary, Transaction
from .repository import Repository

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class PortfolioNotFoundError(LookupError):
    pass


class PortfolioService:
    def __init__(self, repo: Repository):
        self.repo = repo

    def _require(self, portfolio_id: int) -> None:
        if self.repo.get_portfolio(portfolio_id) is None:
            raise PortfolioNotFoundError(portfolio_id)

    @staticmethod
    def build_positions(transactions: list[Transaction]) -> dict[str, Position]:
        """Replay trades in date order. Raises InsufficientQuantityError on an oversell."""
        positions: dict[str, Position] = {}
        for tx in sorted(transactions, key=lambda t: (t.trade_date, t.id)):
            pos = positions.setdefault(tx.symbol, Position(tx.symbol))
            if tx.side is Side.BUY:
                pos.buy(tx.quantity, tx.price)
            else:
                pos.sell(tx.quantity, tx.price)
        return positions

    def record_trade(self, portfolio_id: int, symbol: str, side: Side,
                     quantity: Decimal, price: Decimal, trade_date: date) -> Transaction:
        self._require(portfolio_id)
        symbol = symbol.upper()
        existing = self.repo.list_transactions(portfolio_id)
        # Validate the full history with the new trade before saving it,
        # so a back-dated sell can never create a negative position.
        candidate = Transaction(10**12, portfolio_id, symbol, side, quantity, price, trade_date)
        self.build_positions(existing + [candidate])
        return self.repo.add_transaction(portfolio_id, symbol, side, quantity, price, trade_date)

    def holdings(self, portfolio_id: int) -> list[Holding]:
        self._require(portfolio_id)
        positions = self.build_positions(self.repo.list_transactions(portfolio_id))
        prices = self.repo.get_prices()
        result = []
        for pos in sorted(positions.values(), key=lambda p: p.symbol):
            if pos.quantity == 0:
                continue
            price = prices.get(pos.symbol)
            mv = pos.quantity * price if price is not None else None
            result.append(Holding(
                symbol=pos.symbol,
                quantity=pos.quantity,
                average_cost=money(pos.average_cost),
                cost_basis=money(pos.cost_basis),
                price=price,
                market_value=money(mv) if mv is not None else None,
                unrealized_pnl=money(mv - pos.cost_basis) if mv is not None else None,
            ))
        total = sum((h.market_value for h in result if h.market_value is not None), Decimal("0"))
        if total > 0:
            for h in result:
                if h.market_value is not None:
                    h.weight = (h.market_value / total * 100).quantize(CENT, rounding=ROUND_HALF_UP)
        return result

    def summary(self, portfolio_id: int) -> Summary:
        self._require(portfolio_id)
        positions = self.build_positions(self.repo.list_transactions(portfolio_id))
        holdings = self.holdings(portfolio_id)
        priced = [h for h in holdings if h.market_value is not None]
        return Summary(
            portfolio_id=portfolio_id,
            total_cost_basis=money(sum((h.cost_basis for h in holdings), Decimal("0"))),
            total_market_value=money(sum((h.market_value for h in priced), Decimal("0"))),
            unrealized_pnl=money(sum((h.unrealized_pnl for h in priced), Decimal("0"))),
            realized_pnl=money(sum((p.realized_pnl for p in positions.values()), Decimal("0"))),
            missing_prices=[h.symbol for h in holdings if h.market_value is None],
        )
