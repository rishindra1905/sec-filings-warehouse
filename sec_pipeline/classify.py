"""The one LLM step: label each 8-K with the kind of event it reports.

Why this is measurable
----------------------
Every 8-K lists the "Items" it covers (Item 2.02 = earnings, Item 5.02 =
an executive or director change, ...). EDGAR exposes those item codes as
structured data, so we already have a label for every 8-K for free.

The classifier never sees those codes. We strip the "Item X.XX" headings
out of the document text before classifying (otherwise the model could
just copy the answer, which is label leakage). dbt then compares the
predicted categories with the declared items and reports precision,
recall and F1 per category (model `llm_8k_eval_by_category`).

Two classifiers share one interface so they can be compared on the same filings:
  - "keywords": a regex baseline, free and instant
  - "claude":   Claude via the Anthropic API (costs money, needs ANTHROPIC_API_KEY)
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from html.parser import HTMLParser

from .config import REPO_ROOT, Settings
from .edgar_client import FilingSource
from .extract import read_csv
from .warehouse import Warehouse, pending_8k_filings

log = logging.getLogger(__name__)

ITEM_MAP_SEED = REPO_ROOT / "dbt" / "seeds" / "form_8k_item_categories.csv"
EXCLUDED_CATEGORIES = {"exhibits"}  # Item 9.01 just lists attachments; it is not an event


def load_categories() -> dict[str, str]:
    """category -> description, built from the item map seed (one source of truth)."""
    categories: dict[str, list[str]] = {}
    for row in read_csv(ITEM_MAP_SEED):
        if row["category"] not in EXCLUDED_CATEGORIES:
            categories.setdefault(row["category"], []).append(row["item_title"])
    return {cat: "; ".join(titles) for cat, titles in sorted(categories.items())}


# ---------------------------------------------------------------- text prep


class _TextExtractor(HTMLParser):
    """Collect visible text from an HTML filing; drop scripts, styles and the XBRL header."""

    SKIP = {"script", "style", "ix:header"}
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip_depth += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    text = "".join(parser.parts).replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


# A heading line such as "Item 5.02 Departure of Directors or Certain Officers ..."
_ITEM_HEADING_LINE = re.compile(r"(?im)^\s*item\s+\d{1,2}\.\d{2}\b.*$")
# Any leftover inline mention such as "as described under Item 2.02"
_ITEM_INLINE = re.compile(r"(?i)\bitem\s+\d{1,2}\.\d{2}\b")


def mask_item_headings(text: str) -> str:
    """Remove the item codes and their titles so the classifier cannot read the label."""
    text = _ITEM_HEADING_LINE.sub("", text)
    return _ITEM_INLINE.sub("[item]", text)


# ---------------------------------------------------------------- classifiers


@dataclass
class Prediction:
    categories: list[str]
    summary: str = ""
    model: str = ""
    input_tokens: int | None = None
    output_tokens: int | None = None


class KeywordClassifier:
    """Baseline: one regex per category. Any classifier worth paying for must beat this."""

    name = "keywords"
    RULES = {
        "earnings_results": r"results of operations|financial results|(first|second|third|fourth)[- ]quarter|fiscal (year|quarter)",
        "executive_change": r"\b(resign|retire|appoint|elect)(ed|s|ment|ion)?\b.*\b(officer|director|chief|president)",
        "material_agreement": r"\b(entered into|terminat\w+)\b.*\bagreement\b",
        "acquisition_disposition": r"\b(completed|consummated) the (acquisition|merger|sale|disposition)",
        "debt_financing": r"\b(notes due|credit agreement|term loan|indenture|revolving credit)\b",
        "shareholder_vote": r"annual meeting|special meeting|votes? (cast|for)|broker non-votes",
        "reg_fd_disclosure": r"regulation fd|furnished (and|but) not filed|investor presentation",
        "governance": r"\bbylaws\b|certificate of incorporation|code of (business )?(conduct|ethics)",
        "restructuring_impairment": r"restructuring|reduction in force|impairment charge",
        "auditor_change": r"independent registered public accounting firm.*(dismiss|engage)",
        "cybersecurity_incident": r"cybersecurity incident|unauthorized access|ransomware",
        "bankruptcy": r"chapter 11|bankruptcy|receivership",
        "restatement": r"should no longer be relied upon|restate",
        "change_in_control": r"change in control of the registrant",
        "listing_securities": r"delist|unregistered sales? of equity|notice of failure to satisfy",
        "other_event": r"$^",  # never matched: "other" is what is left when nothing else fits
    }

    def __init__(self, categories: dict[str, str]):
        self.patterns = {
            cat: re.compile(self.RULES[cat], re.IGNORECASE | re.DOTALL) for cat in categories if cat in self.RULES
        }

    def classify(self, text: str) -> Prediction:
        # Search sentence by sentence so ".*" in a rule cannot span the whole document.
        sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
        found = sorted({cat for cat, pat in self.patterns.items() for s in sentences if pat.search(s)})
        return Prediction(categories=found or ["other_event"], model="regex-v1")


SYSTEM_PROMPT = """You label SEC Form 8-K filings by the type of event they report.

The item headings were removed from the text, so judge from the content.
Pick every category that applies (most filings have one or two). Use
"other_event" only when nothing more specific fits.

Categories:
{categories}

Also write a one-sentence, plain-English summary of what happened."""


class ClaudeClassifier:
    """Claude through the Anthropic SDK, with a JSON schema so output is always parseable."""

    name = "claude"

    def __init__(self, categories: dict[str, str], model: str):
        import anthropic  # imported here so the free path needs no API key or package

        self.client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
        self.model = model
        self.system = SYSTEM_PROMPT.format(categories="\n".join(f"- {c}: {d}" for c, d in categories.items()))
        self.schema = {
            "type": "object",
            "properties": {
                "categories": {"type": "array", "items": {"type": "string", "enum": list(categories)}},
                "summary": {"type": "string"},
            },
            "required": ["categories", "summary"],
            "additionalProperties": False,
        }

    def classify(self, text: str) -> Prediction:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=1024,
            system=self.system,
            messages=[{"role": "user", "content": f"<filing>\n{text}\n</filing>"}],
            # Structured output: the reply is guaranteed to match the schema above.
            # Low effort: this is a short classification, not a hard reasoning task.
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": self.schema}},
            # If the model declines a request, let the API retry it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RuntimeError("Model declined to classify this filing")
        data = json.loads(next(b.text for b in response.content if b.type == "text"))
        return Prediction(
            categories=sorted(set(data["categories"])) or ["other_event"],
            summary=data["summary"],
            model=response.model,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )


def get_classifier(settings: Settings, categories: dict[str, str]):
    if settings.classifier == "keywords":
        return KeywordClassifier(categories)
    if settings.classifier == "claude":
        return ClaudeClassifier(categories, settings.claude_model)
    raise ValueError(f"Unknown CLASSIFIER={settings.classifier!r} (expected keywords or claude)")


# ---------------------------------------------------------------- the step


def classify_new_8ks(settings: Settings, wh: Warehouse, source: FilingSource, run_id: str, classifier=None) -> dict:
    """Classify 8-Ks that this classifier has not labeled yet, and append the results."""
    classifier = classifier or get_classifier(settings, load_categories())
    pending = pending_8k_filings(wh, classifier.name, settings.classify_batch_limit)
    rows, counts = [], {"ok": 0, "error": 0}
    for cik, accession, document in pending:
        started = time.monotonic()
        text = ""
        try:
            text = mask_item_headings(html_to_text(source.get_document(cik, accession, document)))
            if not text:
                raise ValueError("empty document")
            pred = classifier.classify(text[: settings.classify_max_chars])
            status = "ok"
        except Exception as exc:  # keep going: one bad filing should not stop the batch
            log.warning("Could not classify %s: %s", accession, exc)
            pred, status = Prediction(categories=[]), "error"
        counts[status] += 1
        rows.append(
            {
                "cik": cik,
                "accession_number": accession,
                "classifier": classifier.name,
                "model": pred.model,
                "predicted_categories": ",".join(pred.categories),
                "summary": pred.summary,
                "input_chars": min(len(text), settings.classify_max_chars),
                "input_tokens": pred.input_tokens,
                "output_tokens": pred.output_tokens,
                "latency_ms": int((time.monotonic() - started) * 1000),
                "status": status,
                "_loaded_at": datetime.now(timezone.utc).replace(tzinfo=None),
                "_run_id": run_id,
            }
        )
    wh.append("classifications_8k", rows)
    log.info("Classified %d 8-Ks with %s: %s", len(rows), classifier.name, counts)
    return counts
