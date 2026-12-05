from pathlib import Path

from factory.cli import EXIT_OK, main
from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.providers import ProviderResponse
from factory.router import Router

ROOT = Path(__file__).resolve().parents[2]


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str | None, str]] = []

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.calls.append((model, system, prompt))
        return ProviderResponse("APPROVE", 10, 5)


def run(tmp_path: Path, extra: list[str]) -> Recorder:
    recorder = Recorder()
    config = load_config(ROOT / "config" / "roles_mock.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    router = Router(config, prices, CostLog(tmp_path / "costs.csv"), {"mock": recorder})
    (tmp_path / "in.txt").write_text("the material", encoding="utf-8")
    code = main(
        ["review", "--ref", "x", "--input", str(tmp_path / "in.txt"),
         "--output", str(tmp_path / "out.md"), "--cost-log", str(tmp_path / "costs.csv"), *extra],
        router=router,
    )  # fmt: skip
    assert code == EXIT_OK
    return recorder


def test_review_defaults_to_the_diff_prompt(tmp_path: Path) -> None:
    rec = run(tmp_path, [])
    _model, system, prompt = rec.calls[0]
    assert system is not None and "strict code reviewer" in system
    assert prompt.startswith("Review this diff:")


def test_system_file_replaces_the_prompt_and_the_prefix(tmp_path: Path) -> None:
    (tmp_path / "sys.txt").write_text("You review specs.", encoding="utf-8")
    rec = run(tmp_path, ["--system-file", str(tmp_path / "sys.txt")])
    _model, system, prompt = rec.calls[0]
    assert system == "You review specs."
    assert prompt.startswith("Material to review:") and "the material" in prompt
