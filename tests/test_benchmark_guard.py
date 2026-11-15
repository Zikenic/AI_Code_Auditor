"""Tests for benchmark execution live safety guards, authorization flags, and output isolation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from tools.evaluate_configs import main


def test_live_mode_without_authorization_flag_is_blocked():
    """Default live mode without explicit authorization or smoke test must exit with code 2."""
    with patch("sys.argv", ["evaluate_configs.py", "--configs", "A", "--mode", "live"]):
        assert main() == 2


def test_smoke_test_allows_bounded_cases_in_live_mode():
    """Smoke test flag allows up to 2 cases in live mode (passes guard)."""
    with patch(
        "sys.argv",
        ["evaluate_configs.py", "--configs", "A", "--mode", "live", "--cases", "CAND-0001", "--smoke-test"],
    ):
        with patch("tools.evaluate_configs.EvaluationRunner", side_effect=RuntimeError("guard_passed")):
            # Guard check passed (code 2 avoided); runner initialization failure returns 1
            assert main() == 1


def test_clean_controls_live_authorization():
    """--allow-clean-controls-live authorizes <= 18 clean controls (passes guard)."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A",
            "--mode", "live",
            "--cases", "CTRL-0001,CTRL-0002",
            "--allow-clean-controls-live",
        ],
    ):
        with patch("tools.evaluate_configs.EvaluationRunner", side_effect=RuntimeError("guard_passed")):
            assert main() == 1


def test_allow_full_benchmark_live_rejects_subsets():
    """--allow-full-benchmark-live with a subset of cases must be rejected with exit code 2."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "live",
            "--cases", "CAND-0001,CAND-0002",
            "--allow-full-benchmark-live",
        ],
    ):
        assert main() == 2


def test_allow_full_benchmark_live_rejects_single_config():
    """--allow-full-benchmark-live with only Config A must be rejected with exit code 2."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
        ],
    ):
        assert main() == 2


def test_allow_full_benchmark_live_rejects_missing_config_a():
    """--allow-full-benchmark-live with B C D but missing A must be rejected with exit code 2."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "B", "C", "D",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
        ],
    ):
        assert main() == 2


def test_allow_full_benchmark_live_rejects_offline_mode():
    """--allow-full-benchmark-live in offline mode must be rejected with exit code 2."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "offline",
            "--cases", "all",
            "--allow-full-benchmark-live",
        ],
    ):
        assert main() == 2


def test_allow_full_benchmark_live_rejects_incompatible_flags():
    """--allow-full-benchmark-live combined with --smoke-test must be rejected with exit code 2."""
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
            "--smoke-test",
        ],
    ):
        assert main() == 2


def test_live_mode_rejects_baseline_output_dir():
    """Live mode attempting to write into historical data/results baseline must be rejected."""
    repo_results = str(Path("data/results").resolve())
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
            "--output-dir", repo_results,
        ],
    ):
        assert main() == 2


def test_live_mode_rejects_non_empty_output_dir(tmp_path: Path):
    """Output directory that already contains files must be rejected to prevent artifact destruction."""
    non_empty_dir = tmp_path / "existing_results"
    non_empty_dir.mkdir(parents=True)
    (non_empty_dir / "old_result.json").write_text("{}", encoding="utf-8")

    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
            "--output-dir", str(non_empty_dir),
        ],
    ):
        assert main() == 2


def test_allow_full_benchmark_live_authorized_invocation(tmp_path: Path):
    """Authorized invocation with A B C D, all 100 cases, and empty output dir passes guard."""
    clean_out = tmp_path / "fresh_run_dir"
    with patch(
        "sys.argv",
        [
            "evaluate_configs.py",
            "--configs", "A", "B", "C", "D",
            "--mode", "live",
            "--cases", "all",
            "--allow-full-benchmark-live",
            "--output-dir", str(clean_out),
        ],
    ):
        with patch("tools.evaluate_configs.EvaluationRunner", side_effect=RuntimeError("guard_passed")):
            # Guard check passed (code 2 avoided); runner initialization failure returns 1
            assert main() == 1
