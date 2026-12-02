"""End to end on the sample data: load twice, classify, check the raw tables."""

from dataclasses import replace

from sec_pipeline.classify import classify_new_8ks
from sec_pipeline.config import get_settings
from sec_pipeline.edgar_client import FixtureSource
from sec_pipeline.load import extract_and_load
from sec_pipeline.warehouse import DuckDBWarehouse


def make(tmp_path, fixtures_dir):
    settings = replace(
        get_settings(),
        source_mode="fixtures",
        fixtures_dir=fixtures_dir,
        watchlist_path=fixtures_dir / "watchlist.csv",
        duckdb_path=tmp_path / "test.duckdb",
    )
    return settings, DuckDBWarehouse(settings.duckdb_path), FixtureSource(fixtures_dir)


def test_load_is_incremental_and_tolerates_bad_cik(tmp_path, fixtures_dir):
    settings, wh, source = make(tmp_path, fixtures_dir)
    first = extract_and_load(settings, wh, "run1", source=source)
    assert first["failed_ciks"] == 1  # the watchlist has one CIK with no data on purpose
    assert first["filings"] == 17

    # Second run: only the lookback window is re-read, not the whole history.
    second = extract_and_load(settings, wh, "run2", source=source)
    assert 0 < second["filings"] < first["filings"]


def test_classify_only_new_filings(tmp_path, fixtures_dir):
    settings, wh, source = make(tmp_path, fixtures_dir)
    extract_and_load(settings, wh, "run1", source=source)
    assert classify_new_8ks(settings, wh, source, "run1") == {"ok": 10, "error": 0}
    assert classify_new_8ks(settings, wh, source, "run2") == {"ok": 0, "error": 0}
