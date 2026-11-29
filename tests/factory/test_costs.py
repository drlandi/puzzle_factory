import tempfile
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from factory.costs import CSV_HEADER, CostLog, Price, PriceTable, load_prices
from factory.errors import ConfigError, UnknownPriceError

ROOT = Path(__file__).resolve().parents[2]
TABLE = PriceTable({"m": Price(Decimal("0.10"), Decimal("0.50"))})


def fixed_clock() -> datetime:
    return datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def test_cost_matches_hand_calculation() -> None:
    # 100K input at $0.10/M = $0.01; 20K output at $0.50/M = $0.01
    assert TABLE.cost("m", 100_000, 20_000) == Decimal("0.020000")


def test_cost_rounds_up_never_down() -> None:
    # 1 input token at $0.10/M is $0.0000001, which must round UP to $0.000001
    assert TABLE.cost("m", 1, 0) == Decimal("0.000001")


def test_zero_tokens_cost_nothing() -> None:
    assert TABLE.cost("m", 0, 0) == Decimal("0.000000")


def test_unknown_model_has_no_price() -> None:
    with pytest.raises(UnknownPriceError):
        TABLE.cost("other", 1, 1)


def test_negative_tokens_rejected() -> None:
    with pytest.raises(ValueError):
        TABLE.cost("m", -1, 0)


def test_load_default_prices() -> None:
    table = load_prices(ROOT / "config" / "prices.toml")
    assert table.has("mock-cheap")
    assert table.price("mock-strong").output_per_mtok == Decimal("10.00")


def test_load_prices_rejects_bad_number(tmp_path: Path) -> None:
    path = tmp_path / "prices.toml"
    path.write_text('[models."x"]\ninput_per_mtok = "abc"\noutput_per_mtok = "1"\n')
    with pytest.raises(ConfigError, match="not a number"):
        load_prices(path)


def test_load_prices_rejects_negative(tmp_path: Path) -> None:
    path = tmp_path / "prices.toml"
    path.write_text('[models."x"]\ninput_per_mtok = "-1"\noutput_per_mtok = "1"\n')
    with pytest.raises(ConfigError, match="non-negative"):
        load_prices(path)


def test_log_creates_header_and_appends(tmp_path: Path) -> None:
    log = CostLog(tmp_path / "metrics" / "costs.csv", clock=fixed_clock)
    log.append(
        ref="#7", role="builder", model="m", input_tokens=10, output_tokens=5, cost=Decimal("0.5")
    )
    lines = (tmp_path / "metrics" / "costs.csv").read_text().splitlines()
    assert lines[0] == ",".join(CSV_HEADER)
    assert lines[1] == "2026-11-29T12:00:00+00:00,#7,builder,m,10,5,0.5"


def test_month_total_only_counts_that_month(tmp_path: Path) -> None:
    path = tmp_path / "costs.csv"
    path.write_text(
        ",".join(CSV_HEADER) + "\n"
        "2026-10-31T23:59:59+00:00,#1,builder,m,1,1,3.00\n"
        "2026-11-01T00:00:00+00:00,#2,builder,m,1,1,1.25\n"
        "2026-11-20T10:00:00+00:00,#3,reviewer,m,1,1,0.75\n"
    )
    log = CostLog(path, clock=fixed_clock)
    assert log.month_total("2026-11") == Decimal("2.00")
    assert log.month_total("2026-10") == Decimal("3.00")
    assert log.current_month_total() == Decimal("2.00")


def test_month_total_of_missing_file_is_zero(tmp_path: Path) -> None:
    assert CostLog(tmp_path / "none.csv", clock=fixed_clock).current_month_total() == 0


def test_wrong_header_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "costs.csv"
    path.write_text("a,b,c\n")
    with pytest.raises(ConfigError, match="unexpected header"):
        CostLog(path, clock=fixed_clock).current_month_total()


@given(st.lists(st.tuples(st.integers(0, 10**6), st.integers(0, 10**6)), max_size=20))
@settings(max_examples=50, deadline=None)
def test_logged_total_equals_sum_of_costs(calls: list[tuple[int, int]]) -> None:
    with tempfile.TemporaryDirectory() as folder:
        log = CostLog(Path(folder) / "costs.csv", clock=fixed_clock)
        expected = Decimal(0)
        for number, (tokens_in, tokens_out) in enumerate(calls):
            cost = TABLE.cost("m", tokens_in, tokens_out)
            log.append(
                ref=f"#{number}",
                role="builder",
                model="m",
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                cost=cost,
            )
            expected += cost
        assert log.month_total("2026-11") == expected
