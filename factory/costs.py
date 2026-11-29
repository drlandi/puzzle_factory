"""Price table, cost computation and the append-only cost log (metrics/costs.csv)."""

import csv
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_UP, Decimal
from pathlib import Path

from .config import parse_decimal, read_toml, require
from .errors import ConfigError, UnknownPriceError

MILLION = Decimal(1_000_000)
MICRO = Decimal("0.000001")

CSV_HEADER = [
    "timestamp",
    "issue_or_pr",
    "role",
    "model",
    "input_tokens",
    "output_tokens",
    "cost_usd",
]

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    """Current time in UTC (injectable in tests)."""
    return datetime.now(UTC)


@dataclass(frozen=True)
class Price:
    """USD per million tokens."""

    input_per_mtok: Decimal
    output_per_mtok: Decimal


class PriceTable:
    """Looks up prices by model name and computes call costs."""

    def __init__(self, prices: dict[str, Price]) -> None:
        self._prices = dict(prices)

    def has(self, model: str) -> bool:
        return model in self._prices

    def price(self, model: str) -> Price:
        try:
            return self._prices[model]
        except KeyError as error:
            raise UnknownPriceError(
                f"no price for model '{model}'; add it to prices.toml after checking "
                "the provider's pricing page"
            ) from error

    def cost(self, model: str, input_tokens: int, output_tokens: int) -> Decimal:
        """Cost in USD, rounded UP to a millionth of a dollar so we never under-count."""
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts must be non-negative")
        price = self.price(model)
        raw = (
            Decimal(input_tokens) * price.input_per_mtok
            + Decimal(output_tokens) * price.output_per_mtok
        ) / MILLION
        return raw.quantize(MICRO, rounding=ROUND_UP)


def load_prices(path: Path) -> PriceTable:
    """Load prices.toml: [models."name"] input_per_mtok / output_per_mtok (strings)."""
    data = read_toml(path)
    models = require(data, "models", str(path))
    if not isinstance(models, dict):
        raise ConfigError("'models' in prices file must be a table")
    prices: dict[str, Price] = {}
    for name, table in models.items():
        where = f"models.{name}"
        if not isinstance(table, dict):
            raise ConfigError(f"{where} must be a table")
        prices[name] = Price(
            input_per_mtok=parse_decimal(
                require(table, "input_per_mtok", where), f"{where}.input_per_mtok"
            ),
            output_per_mtok=parse_decimal(
                require(table, "output_per_mtok", where), f"{where}.output_per_mtok"
            ),
        )
    return PriceTable(prices)


class CostLog:
    """Append-only CSV of every model call and what it cost."""

    def __init__(self, path: Path, clock: Clock = utc_now) -> None:
        self._path = path
        self._clock = clock

    @property
    def path(self) -> Path:
        return self._path

    def _ensure_header(self) -> None:
        if not self._path.exists() or self._path.stat().st_size == 0:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("w", newline="", encoding="utf-8") as handle:
                csv.writer(handle).writerow(CSV_HEADER)
            return
        with self._path.open("r", newline="", encoding="utf-8") as handle:
            header = next(csv.reader(handle), [])
        if header != CSV_HEADER:
            raise ConfigError(f"{self._path} has an unexpected header: {header}")

    def append(
        self,
        *,
        ref: str,
        role: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cost: Decimal,
    ) -> None:
        """Add one row. `ref` is the issue or PR the call belongs to."""
        self._ensure_header()
        stamp = self._clock().astimezone(UTC).isoformat(timespec="seconds")
        with self._path.open("a", newline="", encoding="utf-8") as handle:
            csv.writer(handle).writerow(
                [stamp, ref, role, model, input_tokens, output_tokens, str(cost)]
            )

    def month_total(self, month: str) -> Decimal:
        """Sum of costs for a UTC month given as 'YYYY-MM'."""
        if not self._path.exists():
            return Decimal(0)
        self._ensure_header()
        total = Decimal(0)
        with self._path.open("r", newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["timestamp"].startswith(month):
                    try:
                        total += Decimal(row["cost_usd"])
                    except ArithmeticError as error:
                        raise ConfigError(f"bad cost value in {self._path}: {row}") from error
        return total

    def current_month_total(self) -> Decimal:
        """Total for the current UTC month."""
        month = self._clock().astimezone(UTC).strftime("%Y-%m")
        return self.month_total(month)
