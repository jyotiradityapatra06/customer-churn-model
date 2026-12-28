"""
Milestone 1 tests for centralized configuration, credential-safe logging,
and the run_pipeline.py orchestrator (no destructive stages executed).
"""
from __future__ import annotations

from datetime import date
import logging
from pathlib import Path
import pytest

import run_pipeline
from src.utils import config
from src.utils.logging_config import SecretRedactingFilter, get_logger


def test_config_paths_resolve_to_project_root() -> None:
    expected_root = Path(__file__).resolve().parents[1]
    assert config.PROJECT_ROOT == expected_root
    assert config.RAW_DATA_DIR == expected_root / "data" / "raw"
    assert config.INTERIM_DATA_DIR == expected_root / "data" / "interim"
    assert config.PROCESSED_DATA_DIR == expected_root / "data" / "processed"
    assert config.SQL_DIR == expected_root / "sql"
    assert config.MODELS_DIR == expected_root / "models"
    assert config.REPORTS_DIR == expected_root / "reports"
    assert config.FIGURES_DIR == expected_root / "reports" / "figures"


def test_config_preserves_baseline_business_defaults() -> None:
    cfg = config.get_config()
    assert cfg.random_seed == 42
    assert cfg.customer_count == 15000
    assert cfg.snapshot_date == date(2026, 3, 31)
    assert cfg.extract_date == date(2026, 6, 30)
    assert cfg.prediction_horizon_days == 90
    assert cfg.grace_period_days == 30
    assert cfg.currency == "INR"


def test_config_paths_independent_of_cwd(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    assert config.SCHEMA_SQL_PATH.exists()
    assert config.PROJECT_ROOT != tmp_path


def test_logger_redacts_secrets_and_url_passwords(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(config.ENV_POSTGRES_PASSWORD, "s3cr3t!Pass")
    flt = SecretRedactingFilter()

    record_pw = logging.LogRecord("test", logging.INFO, __file__, 1, "pwd=s3cr3t!Pass", (), None)
    assert flt.filter(record_pw)
    assert "s3cr3t!Pass" not in record_pw.getMessage()
    assert "***REDACTED***" in record_pw.getMessage()

    record_url = logging.LogRecord(
        "test",
        logging.ERROR,
        __file__,
        1,
        "postgresql+psycopg2://alice:hidden123@localhost:5432/churniq",
        (),
        None,
    )
    assert flt.filter(record_url)
    assert "hidden123" not in record_url.getMessage()
    assert "***REDACTED***" in record_url.getMessage()


def test_get_logger_does_not_duplicate_handlers() -> None:
    log1 = get_logger("churniq.test.dedup", level="DEBUG")
    count_first = len(log1.handlers)
    log2 = get_logger("churniq.test.dedup", level="INFO")
    assert log1 is log2
    assert len(log2.handlers) == count_first


def test_pipeline_parse_args_and_dry_run() -> None:
    args = run_pipeline.parse_args(["--stage", "clean"])
    assert args.stage == "clean"
    assert not args.dry_run
    assert not args.force

    exit_code = run_pipeline.main(["--dry-run"])
    assert exit_code == 0


def test_pipeline_blocks_destructive_stage_without_force() -> None:
    exit_code = run_pipeline.main(["--stage", "train"])
    assert exit_code == 2


def test_pipeline_requires_mode_argument() -> None:
    with pytest.raises(SystemExit):
        run_pipeline.parse_args([])


def test_pipeline_stops_on_failed_stage_and_propagates_exit_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    class DummyResult:
        def __init__(self, rc: int) -> None:
            self.returncode = rc

    def fake_run(cmd, cwd=None, env=None, check=False):
        calls.append(list(cmd))
        # Fail immediately on the first stage so subsequent stages must not execute
        return DummyResult(rc=7)

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)
    exit_code = run_pipeline.main(["--all", "--force"])
    assert exit_code == 7
    assert len(calls) == 1


def test_pipeline_dry_run_never_invokes_subprocess(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail_if_called(*args, **kwargs):
        raise AssertionError("subprocess.run must never be called during --dry-run")

    monkeypatch.setattr(run_pipeline.subprocess, "run", fail_if_called)
    exit_code = run_pipeline.main(["--dry-run"])
    assert exit_code == 0


def test_pipeline_reports_missing_prerequisites_with_nonzero_exit(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(run_pipeline, "ENV_FILE_PATH", tmp_path / "missing.env")
    exit_code = run_pipeline.main(["--stage", "features"])
    assert exit_code == 1
