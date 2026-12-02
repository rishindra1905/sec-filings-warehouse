"""Read data from SEC EDGAR, or from local sample files with the same shape.

Two sources implement the same three methods, so the rest of the pipeline
does not care whether it is talking to sec.gov or to tests/fixtures.

EDGAR endpoints used (all free, no API key):
  - https://data.sec.gov/submissions/CIK##########.json
      company profile + its most recent filings (columnar arrays)
  - https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json
      every XBRL financial fact the company has reported
  - https://www.sec.gov/Archives/edgar/data/<cik>/<accession>/<document>
      the filing document itself (we read 8-Ks for the classifier)
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Protocol

import requests

log = logging.getLogger(__name__)

DATA_BASE = "https://data.sec.gov"
ARCHIVES_BASE = "https://www.sec.gov/Archives/edgar/data"


def pad_cik(cik: str | int) -> str:
    """EDGAR's JSON endpoints want the CIK zero-padded to 10 digits."""
    return str(int(cik)).zfill(10)


class FilingSource(Protocol):
    def get_submissions(self, cik: str) -> dict: ...
    def get_company_facts(self, cik: str) -> dict | None: ...
    def get_document(self, cik: str, accession_number: str, primary_document: str) -> str: ...


class RateLimiter:
    """Allow at most `rate` calls per second across threads (simple spacing)."""

    def __init__(self, rate: float):
        self.min_interval = 1.0 / rate
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            if now < self._next_allowed:
                time.sleep(self._next_allowed - now)
                now = self._next_allowed
            self._next_allowed = now + self.min_interval


class EdgarClient:
    """Live client for SEC EDGAR with a polite User-Agent, rate limit and retries."""

    def __init__(self, user_agent: str, max_rps: float = 5, max_retries: int = 4, timeout: int = 30):
        if not user_agent or "@" not in user_agent:
            raise ValueError(
                "SEC requires a descriptive User-Agent with a contact email, "
                "for example SEC_USER_AGENT='sec-filings-warehouse you@example.com'"
            )
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept-Encoding": "gzip, deflate"})
        self.limiter = RateLimiter(max_rps)
        self.max_retries = max_retries
        self.timeout = timeout

    def _get(self, url: str) -> requests.Response | None:
        """GET with retries on 429/5xx and network errors. Returns None on 404."""
        for attempt in range(1, self.max_retries + 1):
            self.limiter.wait()
            try:
                resp = self.session.get(url, timeout=self.timeout)
            except requests.ConnectionError as exc:
                log.warning("Network error on %s (attempt %d): %s", url, attempt, exc)
            else:
                if resp.status_code == 404:
                    return None
                if resp.status_code < 400:
                    return resp
                if resp.status_code not in (429, 500, 502, 503, 504):
                    resp.raise_for_status()
                log.warning("HTTP %s on %s (attempt %d)", resp.status_code, url, attempt)
            time.sleep(2**attempt)  # exponential backoff: 2, 4, 8, 16 seconds
        raise RuntimeError(f"Gave up on {url} after {self.max_retries} attempts")

    def get_submissions(self, cik: str) -> dict:
        resp = self._get(f"{DATA_BASE}/submissions/CIK{pad_cik(cik)}.json")
        if resp is None:
            raise LookupError(f"CIK {cik} not found on EDGAR")
        return resp.json()

    def get_company_facts(self, cik: str) -> dict | None:
        # Some filers (funds, shells) have no XBRL facts; EDGAR answers 404.
        resp = self._get(f"{DATA_BASE}/api/xbrl/companyfacts/CIK{pad_cik(cik)}.json")
        return None if resp is None else resp.json()

    def get_document(self, cik: str, accession_number: str, primary_document: str) -> str:
        folder = accession_number.replace("-", "")
        resp = self._get(f"{ARCHIVES_BASE}/{int(cik)}/{folder}/{primary_document}")
        return "" if resp is None else resp.text


class FixtureSource:
    """Reads sample files from disk. Same interface as EdgarClient, no network."""

    def __init__(self, root: Path):
        self.root = Path(root)

    def get_submissions(self, cik: str) -> dict:
        path = self.root / "submissions" / f"CIK{pad_cik(cik)}.json"
        if not path.exists():
            raise LookupError(f"No fixture for CIK {cik}")
        return json.loads(path.read_text(encoding="utf-8"))

    def get_company_facts(self, cik: str) -> dict | None:
        path = self.root / "companyfacts" / f"CIK{pad_cik(cik)}.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def get_document(self, cik: str, accession_number: str, primary_document: str) -> str:
        path = self.root / "documents" / f"{accession_number}.htm"
        return path.read_text(encoding="utf-8") if path.exists() else ""
