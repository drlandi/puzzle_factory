from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from factory.cli import EXIT_ERROR, EXIT_OK, EXIT_REFUSED, MAX_INPUT_CHARS, main, read_limited
from factory.config import load_config
from factory.costs import CSV_HEADER, CostLog, load_prices
from factory.providers import MockProvider
from factory.router import Router

ROOT = Path(__file__).resolve().parents[2]


def make_router(log: Path, stop: str = "20") -> Router:
    config = load_config(ROOT / "config" / "roles_mock.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    if stop != "20":
        tiny = replace(config.budget, warn_usd=Decimal(stop) / 2, stop_usd=Decimal(stop))
        config = replace(config, budget=tiny)
    return Router(config, prices, CostLog(log), {"mock": MockProvider("APPROVE\n- none")})


def run(tmp_path: Path, command: str, router: Router | None, text: str = "diff here") -> int:
    (tmp_path / "in.txt").write_text(text, encoding="utf-8")
    return main(
        [
            command,
            "--ref", "pr-1",
            "--input", str(tmp_path / "in.txt"),
            "--output", str(tmp_path / "out.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
        ],
        router=router,
    )  # fmt: skip


def test_review_writes_comment_with_cost_footer_and_logs_one_row(tmp_path: Path) -> None:
    code = run(tmp_path, "review", make_router(tmp_path / "costs.csv"))
    assert code == EXIT_OK
    out = (tmp_path / "out.md").read_text(encoding="utf-8")
    assert out.startswith("APPROVE")
    assert "role `reviewer`" in out and "cost $" in out
    rows = (tmp_path / "costs.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0] == ",".join(CSV_HEADER)
    assert len(rows) == 2 and ",pr-1,reviewer," in rows[1]


def test_build_uses_builder_role(tmp_path: Path) -> None:
    assert run(tmp_path, "build", make_router(tmp_path / "costs.csv")) == EXIT_OK
    assert "role `builder`" in (tmp_path / "out.md").read_text(encoding="utf-8")


def test_budget_stop_refuses_with_exit_3_and_spends_nothing(tmp_path: Path) -> None:
    router = make_router(tmp_path / "costs.csv", stop="0.000001")
    assert run(tmp_path, "review", router) == EXIT_REFUSED
    assert "refused" in (tmp_path / "out.md").read_text(encoding="utf-8")
    assert not (tmp_path / "costs.csv").exists()


def test_missing_input_file_is_an_error_not_a_crash(tmp_path: Path) -> None:
    code = main(
        [
            "review",
            "--ref", "pr-1",
            "--input", str(tmp_path / "nope.txt"),
            "--output", str(tmp_path / "out.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
        ],
        router=make_router(tmp_path / "costs.csv"),
    )  # fmt: skip
    assert code == EXIT_ERROR
    assert "failed" in (tmp_path / "out.md").read_text(encoding="utf-8")


def test_long_input_is_truncated(tmp_path: Path) -> None:
    path = tmp_path / "big.txt"
    path.write_text("x" * (MAX_INPUT_CHARS + 500), encoding="utf-8")
    text = read_limited(path)
    assert len(text) < MAX_INPUT_CHARS + 100
    assert "truncated" in text


def test_unknown_command_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["deploy", "--ref", "x", "--input", "a", "--output", "b", "--cost-log", "c"])


def test_smoke_needs_no_input_file_and_uses_smoke_role(tmp_path: Path) -> None:
    config = load_config(ROOT / "config" / "smoke.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    mock = MockProvider("OK")
    router = Router(config, prices, CostLog(tmp_path / "costs.csv"), {"deepseek": mock})
    code = main(
        [
            "smoke",
            "--ref", "smoke",
            "--output", str(tmp_path / "out.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
        ],
        router=router,
    )  # fmt: skip
    assert code == EXIT_OK
    assert mock.calls and mock.calls[0][0] == "deepseek-flash"
    assert ",smoke,smoke,deepseek-flash," in (tmp_path / "costs.csv").read_text(encoding="utf-8")


def test_review_without_input_is_a_usage_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(
            [
                "review",
                "--ref", "pr-1",
                "--output", str(tmp_path / "o.md"),
                "--cost-log", str(tmp_path / "c.csv"),
            ]
        )  # fmt: skip


def test_smoke_can_target_another_role(tmp_path: Path) -> None:
    config = load_config(ROOT / "config" / "smoke.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    mock = MockProvider("OK")
    router = Router(config, prices, CostLog(tmp_path / "costs.csv"), {"anthropic": mock})
    code = main(
        [
            "smoke",
            "--ref", "smoke",
            "--role", "smoke_anthropic",
            "--output", str(tmp_path / "out.md"),
            "--cost-log", str(tmp_path / "costs.csv"),
        ],
        router=router,
    )  # fmt: skip
    assert code == EXIT_OK
    assert mock.calls[0][0] == "claude-haiku-5-5"
    assert ",smoke,smoke_anthropic,claude-haiku-5-5," in (tmp_path / "costs.csv").read_text(encoding="utf-8")
