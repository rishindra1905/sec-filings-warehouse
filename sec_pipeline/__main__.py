"""Command line entry point, used by Airflow and by hand.

python -m sec_pipeline extract-load --start-date 2026-01-01
python -m sec_pipeline classify
"""

from __future__ import annotations

import argparse
import json
import logging
from datetime import date, datetime, timezone

from .classify import classify_new_8ks
from .config import get_settings
from .load import extract_and_load, get_source
from .warehouse import get_warehouse


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="sec_pipeline")
    parser.add_argument("command", choices=["extract-load", "classify"])
    parser.add_argument(
        "--start-date", type=date.fromisoformat, help="Backfill start for companies seen for the first time"
    )
    parser.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("manual__%Y%m%dT%H%M%S"))
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    wh = get_warehouse(settings)
    source = get_source(settings)

    if args.command == "extract-load":
        result = extract_and_load(settings, wh, args.run_id, start_date=args.start_date, source=source)
    else:
        result = classify_new_8ks(settings, wh, source, args.run_id)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
