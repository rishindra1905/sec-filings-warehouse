"""Generate the offline sample data in tests/fixtures.

These are NOT real filings. They are three made-up companies written in the
exact JSON/HTML shapes EDGAR returns, so the pipeline, the dbt models and CI
can run with no network and no cloud account.

Re-generate with:  python tests/fixtures/make_fixtures.py
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

HERE = Path(__file__).parent

COMPANIES = [
    {
        "cik": 900001,
        "name": "Harborview Logistics Inc.",
        "ticker": "HRBV",
        "exchange": "NYSE",
        "sic": "4213",
        "sicDescription": "Trucking (No Local)",
        "state": "DE",
        "fye": "1231",
    },
    {
        "cik": 900002,
        "name": "Cedar Peak Software Corp",
        "ticker": "CPKS",
        "exchange": "Nasdaq",
        "sic": "7372",
        "sicDescription": "Services-Prepackaged Software",
        "state": "DE",
        "fye": "0630",
    },
    {
        "cik": 900003,
        "name": "Lumen Ridge Bancorp",
        "ticker": "LRBC",
        "exchange": "Nasdaq",
        "sic": "6022",
        "sicDescription": "State Commercial Banks",
        "state": "OH",
        "fye": "1231",
    },
]

# (cik, accession, form, filing_date, report_date, items, body paragraphs or None)
FILINGS = [
    (900001, "0000900001-26-000004", "10-K", "2026-02-20", "2025-12-31", "", None),
    (900001, "0000900001-26-000011", "10-Q", "2026-05-06", "2026-03-31", "", None),
    (
        900001,
        "0000900001-26-000019",
        "8-K",
        "2026-08-05",
        "2026-08-05",
        "2.02,9.01",
        [
            (
                "Item 2.02 Results of Operations and Financial Condition.",
                "On August 5, 2026, Harborview Logistics Inc. issued a press release announcing its financial "
                "results for the second quarter ended June 30, 2026. Revenue grew 6% to $412 million. "
                "A copy of the press release is attached as Exhibit 99.1.",
            ),
            ("Item 9.01 Financial Statements and Exhibits.", "Exhibit 99.1 Press release dated August 5, 2026."),
        ],
    ),
    (900001, "0000900001-26-000020", "10-Q", "2026-08-06", "2026-06-30", "", None),
    (
        900001,
        "0000900001-26-000024",
        "8-K",
        "2026-09-15",
        "2026-09-12",
        "5.02",
        [
            (
                "Item 5.02 Departure of Directors or Certain Officers; Election of Directors; Appointment of Certain Officers.",
                "On September 12, 2026, Maria Okafor notified the Company of her decision to resign as Chief Financial "
                "Officer, effective October 1, 2026. The Board appointed Daniel Reyes, currently Vice President of "
                "Finance, to serve as Chief Financial Officer. Mr. Reyes will receive an annual base salary of $450,000.",
            ),
        ],
    ),
    (
        900001,
        "0000900001-26-000027",
        "8-K",
        "2026-10-20",
        "2026-10-16",
        "1.01,2.03,9.01",
        [
            (
                "Item 1.01 Entry into a Material Definitive Agreement.",
                "On October 16, 2026, the Company entered into a Credit Agreement with a syndicate of lenders "
                "providing for a $600 million revolving credit facility maturing in 2031.",
            ),
            (
                "Item 2.03 Creation of a Direct Financial Obligation.",
                "The information under the prior section regarding the revolving credit facility is incorporated by reference.",
            ),
            ("Item 9.01 Financial Statements and Exhibits.", "Exhibit 10.1 Credit Agreement."),
        ],
    ),
    (
        900001,
        "0000900001-26-000031",
        "8-K",
        "2026-11-20",
        "2026-11-18",
        "2.05,9.01",
        [
            (
                "Item 2.05 Costs Associated with Exit or Disposal Activities.",
                "On November 18, 2026, the Board approved a restructuring plan to close two regional terminals, "
                "including a reduction in force of approximately 180 employees. The Company expects to record "
                "pre-tax charges of $14 million to $18 million.",
            ),
            ("Item 9.01 Financial Statements and Exhibits.", "Exhibit 99.1 Press release."),
        ],
    ),
    (
        900002,
        "0000900002-26-000009",
        "8-K",
        "2026-07-30",
        "2026-07-30",
        "2.02,7.01,9.01",
        [
            (
                "Item 2.02 Results of Operations and Financial Condition.",
                "On July 30, 2026, Cedar Peak Software Corp announced financial results for its fourth quarter and "
                "fiscal year ended June 30, 2026. Annual recurring revenue reached $1.1 billion.",
            ),
            (
                "Item 7.01 Regulation FD Disclosure.",
                "The Company will hold an investor day and has posted an investor presentation to its website. "
                "This information is furnished and not filed for purposes of Section 18 of the Exchange Act.",
            ),
            (
                "Item 9.01 Financial Statements and Exhibits.",
                "Exhibit 99.1 Press release. Exhibit 99.2 Investor presentation.",
            ),
        ],
    ),
    (900002, "0000900002-26-000012", "10-K", "2026-08-21", "2026-06-30", "", None),
    (
        900002,
        "0000900002-26-000015",
        "8-K",
        "2026-09-02",
        "2026-09-01",
        "2.01,9.01",
        [
            (
                "Item 2.01 Completion of Acquisition or Disposition of Assets.",
                "On September 1, 2026, the Company completed the acquisition of Brightfield Data Labs, Inc. for "
                "approximately $240 million in cash, funded from cash on hand.",
            ),
            (
                "Item 9.01 Financial Statements and Exhibits.",
                "Pro forma financial information will be filed by amendment.",
            ),
        ],
    ),
    (900002, "0000900002-26-000018", "10-Q", "2026-11-05", "2026-09-30", "", None),
    (
        900002,
        "0000900002-26-000021",
        "8-K",
        "2026-11-10",
        "2026-11-10",
        "8.01",
        [
            (
                "Item 8.01 Other Events.",
                "On November 10, 2026, the Board of Directors authorized a new share repurchase program of up to "
                "$500 million of the Company's common stock. Repurchases may be made from time to time in the open market.",
            ),
        ],
    ),
    (900003, "0000900003-26-000002", "10-K", "2026-03-02", "2025-12-31", "", None),
    (
        900003,
        "0000900003-26-000007",
        "8-K",
        "2026-06-25",
        "2026-06-23",
        "5.07",
        [
            (
                "Item 5.07 Submission of Matters to a Vote of Security Holders.",
                "At the Annual Meeting of Shareholders held on June 23, 2026, shareholders elected all nine director "
                "nominees and ratified the appointment of the independent auditor. Votes cast: For 41,203,118; "
                "Against 1,022,410; Abstain 88,301; Broker non-votes 3,410,992.",
            ),
        ],
    ),
    (
        900003,
        "0000900003-26-000010",
        "8-K",
        "2026-10-16",
        "2026-10-16",
        "2.02,9.01",
        [
            (
                "Item 2.02 Results of Operations and Financial Condition.",
                "Lumen Ridge Bancorp reported third quarter 2026 net income of $21.4 million, or $1.12 per diluted share, "
                "compared with $19.8 million in the third quarter of 2025.",
            ),
            ("Item 9.01 Financial Statements and Exhibits.", "Exhibit 99.1 Earnings release."),
        ],
    ),
    (900003, "0000900003-26-000011", "10-Q", "2026-11-04", "2026-09-30", "", None),
    (
        900003,
        "0000900003-26-000014",
        "8-K",
        "2026-11-18",
        "2026-11-17",
        "5.02,5.03",
        [
            (
                "Item 5.02 Departure of Directors or Certain Officers.",
                "On November 17, 2026, the Board elected Priya Natarajan as a director, effective January 1, 2027. "
                "She will serve on the Audit and Risk Committees.",
            ),
            (
                "Item 5.03 Amendments to Articles of Incorporation or Bylaws.",
                "The Board also approved amended and restated Bylaws to adopt a majority voting standard in "
                "uncontested director elections.",
            ),
        ],
    ),
]

# (cik, concept, unit, start, end, value, accession, fy, fp, form, filed)
FACTS = [
    (
        900001,
        "Revenues",
        "USD",
        "2025-01-01",
        "2025-12-31",
        1_598_000_000,
        "0000900001-26-000004",
        2025,
        "FY",
        "10-K",
        "2026-02-20",
    ),
    (
        900001,
        "NetIncomeLoss",
        "USD",
        "2025-01-01",
        "2025-12-31",
        96_400_000,
        "0000900001-26-000004",
        2025,
        "FY",
        "10-K",
        "2026-02-20",
    ),
    (
        900001,
        "Assets",
        "USD",
        None,
        "2025-12-31",
        2_310_000_000,
        "0000900001-26-000004",
        2025,
        "FY",
        "10-K",
        "2026-02-20",
    ),
    (
        900001,
        "Revenues",
        "USD",
        "2026-01-01",
        "2026-03-31",
        389_000_000,
        "0000900001-26-000011",
        2026,
        "Q1",
        "10-Q",
        "2026-05-06",
    ),
    (
        900001,
        "Revenues",
        "USD",
        "2026-04-01",
        "2026-06-30",
        412_000_000,
        "0000900001-26-000020",
        2026,
        "Q2",
        "10-Q",
        "2026-08-06",
    ),
    (
        900001,
        "NetIncomeLoss",
        "USD",
        "2026-04-01",
        "2026-06-30",
        27_100_000,
        "0000900001-26-000020",
        2026,
        "Q2",
        "10-Q",
        "2026-08-06",
    ),
    (
        900001,
        "Assets",
        "USD",
        None,
        "2026-06-30",
        2_402_000_000,
        "0000900001-26-000020",
        2026,
        "Q2",
        "10-Q",
        "2026-08-06",
    ),
    (
        900002,
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "USD",
        "2025-07-01",
        "2026-06-30",
        1_064_000_000,
        "0000900002-26-000012",
        2026,
        "FY",
        "10-K",
        "2026-08-21",
    ),
    (
        900002,
        "NetIncomeLoss",
        "USD",
        "2025-07-01",
        "2026-06-30",
        151_000_000,
        "0000900002-26-000012",
        2026,
        "FY",
        "10-K",
        "2026-08-21",
    ),
    (
        900002,
        "Assets",
        "USD",
        None,
        "2026-06-30",
        3_870_000_000,
        "0000900002-26-000012",
        2026,
        "FY",
        "10-K",
        "2026-08-21",
    ),
    (
        900002,
        "EarningsPerShareDiluted",
        "USD/shares",
        "2025-07-01",
        "2026-06-30",
        2.41,
        "0000900002-26-000012",
        2026,
        "FY",
        "10-K",
        "2026-08-21",
    ),
    (
        900002,
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "USD",
        "2026-07-01",
        "2026-09-30",
        284_000_000,
        "0000900002-26-000018",
        2027,
        "Q1",
        "10-Q",
        "2026-11-05",
    ),
    (
        900003,
        "NetIncomeLoss",
        "USD",
        "2025-01-01",
        "2025-12-31",
        77_900_000,
        "0000900003-26-000002",
        2025,
        "FY",
        "10-K",
        "2026-03-02",
    ),
    (
        900003,
        "Assets",
        "USD",
        None,
        "2025-12-31",
        8_940_000_000,
        "0000900003-26-000002",
        2025,
        "FY",
        "10-K",
        "2026-03-02",
    ),
    (
        900003,
        "StockholdersEquity",
        "USD",
        None,
        "2025-12-31",
        902_000_000,
        "0000900003-26-000002",
        2025,
        "FY",
        "10-K",
        "2026-03-02",
    ),
    (
        900003,
        "NetIncomeLoss",
        "USD",
        "2026-07-01",
        "2026-09-30",
        21_400_000,
        "0000900003-26-000011",
        2026,
        "Q3",
        "10-Q",
        "2026-11-04",
    ),
    (
        900003,
        "Assets",
        "USD",
        None,
        "2026-09-30",
        9_120_000_000,
        "0000900003-26-000011",
        2026,
        "Q3",
        "10-Q",
        "2026-11-04",
    ),
    # A concept we do not track: the loader must skip it.
    (
        900003,
        "InterestExpense",
        "USD",
        "2026-07-01",
        "2026-09-30",
        31_000_000,
        "0000900003-26-000011",
        2026,
        "Q3",
        "10-Q",
        "2026-11-04",
    ),
]


def submissions(company: dict) -> dict:
    mine = sorted((f for f in FILINGS if f[0] == company["cik"]), key=lambda f: f[3], reverse=True)
    return {
        "cik": str(company["cik"]),
        "entityType": "operating",
        "sic": company["sic"],
        "sicDescription": company["sicDescription"],
        "name": company["name"],
        "tickers": [company["ticker"]],
        "exchanges": [company["exchange"]],
        "stateOfIncorporation": company["state"],
        "fiscalYearEnd": company["fye"],
        "filings": {
            "recent": {
                "accessionNumber": [f[1] for f in mine],
                "filingDate": [f[3] for f in mine],
                "reportDate": [f[4] for f in mine],
                "acceptanceDateTime": [f"{f[3]}T16:05:12.000Z" for f in mine],
                "form": [f[2] for f in mine],
                "items": [f[5] for f in mine],
                "size": [24_000 if f[6] else 2_400_000 for f in mine],
                "isXBRL": [1 for _ in mine],
                "primaryDocument": [f"{f[2].lower().replace('-', '')}-{f[3]}.htm" for f in mine],
                "primaryDocDescription": [f[2] for f in mine],
            },
            "files": [],
        },
    }


def companyfacts(company: dict) -> dict:
    facts: dict = {"us-gaap": {}}
    for cik, concept, unit, start, end, val, accn, fy, fp, form, filed in FACTS:
        if cik != company["cik"]:
            continue
        point = {"end": end, "val": val, "accn": accn, "fy": fy, "fp": fp, "form": form, "filed": filed}
        if start:
            point["start"] = start
        node = facts["us-gaap"].setdefault(concept, {"label": concept, "description": "", "units": {}})
        node["units"].setdefault(unit, []).append(point)
    return {"cik": company["cik"], "entityName": company["name"], "facts": facts}


def document(company: dict, filing: tuple) -> str:
    sections = "\n".join(f"<p><b>{heading}</b></p>\n<p>{body}</p>" for heading, body in filing[6])
    return f"""<html><head><title>8-K</title><style>p {{ margin: 0 }}</style></head><body>
<p>UNITED STATES SECURITIES AND EXCHANGE COMMISSION</p>
<p>FORM 8-K</p>
<p>CURRENT REPORT Pursuant to Section 13 or 15(d) of the Securities Exchange Act of 1934</p>
<p>{company["name"]}</p>
{sections}
<p>SIGNATURES</p>
</body></html>
"""


def main() -> None:
    for sub in ("submissions", "companyfacts", "documents"):
        (HERE / sub).mkdir(exist_ok=True)
    by_cik = {c["cik"]: c for c in COMPANIES}
    for c in COMPANIES:
        padded = str(c["cik"]).zfill(10)
        (HERE / "submissions" / f"CIK{padded}.json").write_text(json.dumps(submissions(c), indent=1))
        (HERE / "companyfacts" / f"CIK{padded}.json").write_text(json.dumps(companyfacts(c), indent=1))
    for f in FILINGS:
        if f[6]:
            (HERE / "documents" / f"{f[1]}.htm").write_text(document(by_cik[f[0]], f))
    with open(HERE / "watchlist.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["cik", "ticker", "company_name"])
        w.writerows([c["cik"], c["ticker"], c["name"]] for c in COMPANIES)
        w.writerow([999999, "MISSING", "Company with no data (tests error handling)"])


if __name__ == "__main__":
    main()
