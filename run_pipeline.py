"""
ChurnIQ One-Command Pipeline Orchestrator (Phase 1, Milestone 1).

Coordinates existing pipeline stages in dependency order without duplicating
business logic. Supports --dry-run (strictly read-only), single-stage execution,
and safe overwrite protection requiring --force for destructive stages.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import os
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.config import (
    BEST_MODEL_PATH,
    CUSTOMER_COUNT,
    ENV_FILE_PATH,
    EXPECTED_ROW_COUNTS,
    FEATURES_SNAPSHOT_PATH,
    INTERIM_DATA_DIR,
    PROJECT_ROOT as CFG_ROOT,
    RANDOM_SEED,
    RAW_DATA_DIR,
    SCHEMA_SQL_PATH,
    SQL_OUTPUTS_DIR,
    VALIDATION_SCRIPT_PATH,
)
from src.utils.logging_config import get_logger

STAGE_ORDER: tuple[str, ...] = (
    "generate",
    "clean",
    "validate",
    "ingest",
    "analyze",
    "features",
    "train",
)


@dataclass(frozen=True)
class StageSpec:
    name: str
    description: str
    command: tuple[str, ...]
    required_paths: tuple[Path, ...]
    output_paths: tuple[Path, ...]
    destructive: bool = False
    requires_env: bool = False


def build_stage_specs(python_executable: str | None = None) -> dict[str, StageSpec]:
    py = python_executable or sys.executable
    raw_csvs = tuple(RAW_DATA_DIR / f"{tbl}.csv" for tbl in EXPECTED_ROW_COUNTS)
    interim_csvs = tuple(INTERIM_DATA_DIR / f"{tbl}.csv" for tbl in EXPECTED_ROW_COUNTS)

    return {
        "generate": StageSpec(
            name="generate",
            description="Generate synthetic ChurnIQ CSV datasets into data/raw/",
            command=(
                py,
                "-m",
                "src.ingestion.generate_churniq",
                "--customers",
                str(CUSTOMER_COUNT),
                "--seed",
                str(RANDOM_SEED),
                "--out",
                str(RAW_DATA_DIR),
            ),
            required_paths=(CFG_ROOT / "src" / "ingestion" / "generate_churniq.py",),
            output_paths=raw_csvs,
            destructive=True,
        ),
        "clean": StageSpec(
            name="clean",
            description="Clean raw CSVs and export standardized tables to data/interim/",
            command=(py, "-m", "src.cleaning.clean_data"),
            required_paths=raw_csvs,
            output_paths=interim_csvs,
            destructive=False,
        ),
        "validate": StageSpec(
            name="validate",
            description="Run synthetic data integrity checks (docs/validation/validate.py)",
            command=(py, str(VALIDATION_SCRIPT_PATH)),
            required_paths=(VALIDATION_SCRIPT_PATH,) + raw_csvs,
            output_paths=(),
            destructive=False,
        ),
        "ingest": StageSpec(
            name="ingest",
            description="Apply DDL schema and ingest cleaned tables into PostgreSQL (resets tables!)",
            command=(py, "-m", "src.ingestion.ingest_to_postgres"),
            required_paths=(SCHEMA_SQL_PATH,) + interim_csvs,
            output_paths=(),
            destructive=True,
            requires_env=True,
        ),
        "analyze": StageSpec(
            name="analyze",
            description="Create Power BI views and export SQL business analysis CSVs",
            command=(py, "-m", "src.database.run_analysis"),
            required_paths=(
                CFG_ROOT / "sql" / "02_business_analysis.sql",
                CFG_ROOT / "sql" / "03_powerbi_views.sql",
            ),
            output_paths=(SQL_OUTPUTS_DIR / "executive_kpi_summary.csv",),
            destructive=False,
            requires_env=True,
        ),
        "features": StageSpec(
            name="features",
            description="Build leakage-free ML feature matrix snapshot (<= 2026-03-31)",
            command=(py, "-m", "src.features.build_features"),
            required_paths=(CFG_ROOT / "src" / "features" / "build_features.py",),
            output_paths=(FEATURES_SNAPSHOT_PATH,),
            destructive=False,
            requires_env=True,
        ),
        "train": StageSpec(
            name="train",
            description="Train/evaluate ML models, save best pipeline, figures, and DB predictions",
            command=(py, "-m", "src.models.train_models"),
            required_paths=(FEATURES_SNAPSHOT_PATH,),
            output_paths=(BEST_MODEL_PATH,),
            destructive=True,
            requires_env=True,
        ),
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="run_pipeline.py",
        description="Run ChurnIQ pipeline stages in dependency order.",
    )
    mode = parser.add_mutually_exclusive_group(required=False)
    mode.add_argument(
        "--stage",
        choices=STAGE_ORDER,
        help="Run a single pipeline stage.",
    )
    mode.add_argument(
        "--all",
        action="store_true",
        help="Run all pipeline stages in dependency order.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Read-only plan: print stages, prerequisite status, and commands without executing.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Explicitly authorize destructive stages (overwrite raw data, reset DB tables, overwrite model).",
    )
    parser.add_argument(
        "--log-level",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
        default=None,
        help="Override logging verbosity (default: CHURNIQ_LOG_LEVEL or INFO).",
    )
    args = parser.parse_args(argv)
    if not args.stage and not args.all and not args.dry_run:
        parser.error("Specify one of --stage, --all, or --dry-run (or use --help).")
    return args


def resolve_stages(args: argparse.Namespace) -> list[str]:
    if args.stage:
        return [args.stage]
    return list(STAGE_ORDER)


def check_prerequisites(spec: StageSpec) -> list[str]:
    issues: list[str] = []
    if spec.requires_env and not ENV_FILE_PATH.exists():
        issues.append(f"Missing environment file: {ENV_FILE_PATH} (copy from .env.example)")
    for req in spec.required_paths:
        if not req.exists():
            issues.append(f"Missing required path: {req}")
    return issues


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logger = get_logger("run_pipeline", level=args.log_level)
    stages = resolve_stages(args)
    specs = build_stage_specs(sys.executable)

    logger.info("ChurnIQ pipeline root: %s", CFG_ROOT)
    logger.info("Selected stages: %s (dry_run=%s, force=%s)", stages, args.dry_run, args.force)

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{CFG_ROOT}{os.pathsep}{existing_pp}" if existing_pp else str(CFG_ROOT)
    if args.log_level:
        env["CHURNIQ_LOG_LEVEL"] = args.log_level

    for stage_name in stages:
        spec = specs[stage_name]
        issues = check_prerequisites(spec)
        existing_outputs = [p for p in spec.output_paths if p.exists()]

        if args.dry_run:
            status = "READY" if not issues else f"BLOCKED ({len(issues)} issue(s))"
            logger.info("[DRY-RUN] Stage '%s': %s — %s", stage_name, status, spec.description)
            logger.info("[DRY-RUN]   Command: %s", " ".join(spec.command))
            if spec.destructive and not args.force:
                logger.info("[DRY-RUN]   Note: destructive stage requires --force to execute.")
            for issue in issues:
                logger.warning("[DRY-RUN]   Prerequisite: %s", issue)
            if existing_outputs:
                logger.info("[DRY-RUN]   Existing outputs detected: %d file(s)", len(existing_outputs))
            continue

        if spec.destructive and not args.force:
            logger.error(
                "Stage '%s' is destructive (may overwrite existing data/models or reset DB tables). "
                "Re-run with --force to authorize.",
                stage_name,
            )
            return 2

        if issues:
            logger.error("Prerequisites failed for stage '%s':", stage_name)
            for issue in issues:
                logger.error("  - %s", issue)
            if stage_name == "validate":
                logger.error(
                    "Note: docs/validation/validate.py expects CSVs directly under ./data/. "
                    "Use pytest (tests/test_cleaning.py) to validate data/raw/ and data/interim/."
                )
            return 1

        logger.info("Starting stage '%s': %s", stage_name, spec.description)
        t0 = time.perf_counter()
        result = subprocess.run(spec.command, cwd=str(CFG_ROOT), env=env, check=False)
        elapsed = time.perf_counter() - t0
        if result.returncode != 0:
            logger.error(
                "Stage '%s' failed with exit code %d after %.2fs. Stopping pipeline.",
                stage_name,
                result.returncode,
                elapsed,
            )
            return result.returncode
        logger.info("Completed stage '%s' in %.2fs", stage_name, elapsed)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
