"""CLI entrypoint for validated Arogyaone dataset ingestion (--dry-run / --apply)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

from app.db.session import dispose_engine, get_session_factory
from app.services.dataset_ingestion import (
    IngestionValidationError,
    PartialDatabaseStateError,
    get_default_dataset_zip,
    run_apply,
    run_dry_run,
)


def _write_json_report(path_str: str | None, payload: dict[str, Any]) -> None:
    if not path_str:
        return
    out_path = Path(path_str)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and import Arogyaone CSV dataset archive into PostgreSQL."
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate archive and compute intended inserts without touching the database.",
    )
    mode_group.add_argument(
        "--apply",
        action="store_true",
        help="Validate archive, import into empty PostgreSQL tables, and reconcile row-by-row.",
    )
    parser.add_argument(
        "--zip-path",
        type=Path,
        default=None,
        help="Optional path to dataset ZIP archive (defaults to DATASET_ZIP_PATH configuration).",
    )
    parser.add_argument(
        "--report-json",
        type=str,
        default=None,
        help="Optional path to write machine-readable JSON reconciliation output.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    zip_path = args.zip_path if args.zip_path is not None else get_default_dataset_zip()

    try:
        if args.dry_run:
            result = run_dry_run(zip_path=zip_path)
            _write_json_report(args.report_json, result)
            print(json.dumps(result, indent=2, default=str))
            return 0

        session_factory = get_session_factory()
        with session_factory() as session:
            result = run_apply(session=session, zip_path=zip_path)
        _write_json_report(args.report_json, result)
        print(json.dumps(result, indent=2, default=str))
        return 0

    except IngestionValidationError as exc:
        err_payload = {"status": "validation_failed", "error": str(exc)}
        _write_json_report(args.report_json, err_payload)
        print(json.dumps(err_payload, indent=2), file=sys.stderr)
        return 1
    except PartialDatabaseStateError as exc:
        _write_json_report(args.report_json, exc.recovery_report)
        print(json.dumps(exc.recovery_report, indent=2, default=str), file=sys.stderr)
        return 2
    finally:
        dispose_engine()


if __name__ == "__main__":
    raise SystemExit(main())
