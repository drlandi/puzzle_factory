"""Tests scripts/cost_log.sh against a local bare git repo instead of GitHub."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "cost_log.sh"

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def run_script(remote: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "COST_LOG_REMOTE": str(remote)}
    env.pop("GITHUB_TOKEN", None)
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, check=False
    )


def make_remote(tmp_path: Path) -> Path:
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "--quiet", str(remote)], check=True)
    return remote


def remote_file(remote: Path) -> str:
    done = subprocess.run(
        ["git", "--git-dir", str(remote), "show", "cost-log:costs.csv"],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    return done.stdout


def test_first_run_creates_branch_and_later_runs_append(tmp_path: Path) -> None:
    remote = make_remote(tmp_path)

    first = tmp_path / "run1"
    assert run_script(remote, "fetch", str(first)).returncode == 0
    (first / "costs.csv").write_text("header\nrow1\n", encoding="utf-8")
    assert run_script(remote, "publish", str(first), "first").returncode == 0
    assert remote_file(remote) == "header\nrow1\n"

    second = tmp_path / "run2"
    assert run_script(remote, "fetch", str(second)).returncode == 0
    assert (second / "costs.csv").read_text(encoding="utf-8") == "header\nrow1\n"
    with (second / "costs.csv").open("a", encoding="utf-8") as handle:
        handle.write("row2\n")
    assert run_script(remote, "publish", str(second), "second").returncode == 0
    assert remote_file(remote) == "header\nrow1\nrow2\n"


def test_publish_with_no_change_does_nothing(tmp_path: Path) -> None:
    remote = make_remote(tmp_path)
    work = tmp_path / "run"
    run_script(remote, "fetch", str(work))
    (work / "costs.csv").write_text("header\n", encoding="utf-8")
    assert run_script(remote, "publish", str(work), "one").returncode == 0
    again = tmp_path / "again"
    run_script(remote, "fetch", str(again))
    done = run_script(remote, "publish", str(again), "nothing new")
    assert done.returncode == 0 and "unchanged" in done.stdout


def test_bad_usage_exits_2(tmp_path: Path) -> None:
    assert run_script(tmp_path / "x.git").returncode == 2
    assert run_script(tmp_path / "x.git", "explode", str(tmp_path / "d")).returncode == 2
