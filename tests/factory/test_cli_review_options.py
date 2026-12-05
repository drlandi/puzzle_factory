from pathlib import Path

from factory.cli import EXIT_ERROR, EXIT_OK, main
from factory.config import load_config
from factory.costs import CostLog, load_prices
from factory.providers import ProviderResponse
from factory.router import Router

ROOT = Path(__file__).resolve().parents[2]


class Recorder:
    def __init__(self, reply: str = "APPROVE") -> None:
        self.reply = reply
        self.calls: list[tuple[str, str | None, str]] = []

    def complete(
        self, model: str, system: str | None, prompt: str, max_output_tokens: int
    ) -> ProviderResponse:
        self.calls.append((model, system, prompt))
        return ProviderResponse(self.reply, 10, 5)


def run(tmp_path: Path, extra: list[str], reply: str = "APPROVE", expect: int = EXIT_OK) -> Recorder:
    recorder = Recorder(reply)
    config = load_config(ROOT / "config" / "roles_mock.toml")
    prices = load_prices(ROOT / "config" / "prices.toml")
    router = Router(config, prices, CostLog(tmp_path / "costs.csv"), {"mock": recorder})
    (tmp_path / "in.txt").write_text("the material", encoding="utf-8")
    code = main(
        ["review", "--ref", "x", "--input", str(tmp_path / "in.txt"),
         "--output", str(tmp_path / "out.md"), "--cost-log", str(tmp_path / "costs.csv"), *extra],
        router=router,
    )  # fmt: skip
    assert code == expect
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


def test_empty_model_text_is_reported_as_a_failure(tmp_path: Path) -> None:
    run(tmp_path, [], reply="  \n", expect=EXIT_ERROR)
    text = (tmp_path / "out.md").read_text(encoding="utf-8")
    assert "returned no text" in text and "max_output_tokens" in text and "factory call" in text
