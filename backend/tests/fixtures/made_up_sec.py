"""Small made-up copies of the SEC's files, at the same addresses and with the same layout."""

import json
import zipfile
from pathlib import Path

FACTS_FILE = "Archives/edgar/daily-index/xbrl/companyfacts.zip"
TICKERS_FILE = "files/company_tickers.json"
INDUSTRIES_PAGE = "data-research/sec-markets-data/financial-statement-data-sets"
INDUSTRIES_FOLDER = "files/dera/financial-statement-data-sets"
QUARTERS = ["2013q2", "2013q1", "2012q4", "2012q3"]

SHARE_TAGS = (
    "EntityCommonStockSharesOutstanding",
    "CommonStockSharesOutstanding",
    "WeightedAverageNumberOfSharesOutstandingBasic",
)


def filing(form: str, filed: str, *facts: tuple) -> list[dict]:
    """Facts are (tag, end, value) for a balance, or (tag, start, end, value) for a period."""
    return [
        {"tag": tag, "end": end, "val": value, "form": form, "filed": filed}
        | ({"start": start[0]} if start else {})
        for tag, *start, end, value in facts
    ]


def in_thousands(filings: list[list[dict]]) -> list[list[dict]]:
    return [[fact | {"val": 1000 * fact["val"]} for fact in one] for one in filings]


def company_facts(cik: int, filings: list[list[dict]]) -> dict:
    sections: dict = {"dei": {}, "us-gaap": {}}
    for fact in (f for one in filings for f in one):
        tag = fact["tag"]
        section = "dei" if tag.startswith("Entity") else "us-gaap"
        item = sections[section].setdefault(tag, {"label": tag, "description": "", "units": {}})
        unit = "shares" if tag in SHARE_TAGS else "USD"
        item["units"].setdefault(unit, []).append({k: v for k, v in fact.items() if k != "tag"})
    return {"cik": cik, "entityName": f"Company {cik}", "facts": sections}


def write_sec(
    folder: Path,
    companies: dict[str, list[list[dict]]],
    industries: dict[str, int | None] | None = None,
    unlisted: list[list[list[dict]]] | None = None,
    older_industries: dict[str, int] | None = None,
) -> None:
    """`companies` is each ticker's filings. `unlisted` is filings of companies with no ticker.

    Everyone makes machinery (industry 3500) unless `industries` says otherwise. None means the
    company filed nothing in the latest quarter. `older_industries` is for a year before.
    """
    ciks = {ticker: 1000 + i for i, ticker in enumerate(companies)}
    by_cik = {ciks[t]: filings for t, filings in companies.items()}
    by_cik |= {5000 + i: filings for i, filings in enumerate(unlisted or [])}
    for file in (FACTS_FILE, TICKERS_FILE, INDUSTRIES_PAGE, f"{INDUSTRIES_FOLDER}/x"):
        (folder / file).parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(folder / FACTS_FILE, "w") as z:
        for cik, filings in by_cik.items():
            z.writestr(f"CIK{cik:010}.json", json.dumps(company_facts(cik, filings)))
        z.writestr("CIK0000009999.json", "{}")  # some companies have nothing in theirs

    tickers = [{"cik_str": cik, "ticker": t, "title": t} for t, cik in ciks.items()]
    (folder / TICKERS_FILE).write_text(json.dumps(dict(enumerate(tickers))))

    # The page also links to a fifth quarter, which we don't need, so there is no file for it.
    (folder / INDUSTRIES_PAGE).write_text(
        "".join(
            f'<a href="/{INDUSTRIES_FOLDER}/{q}.zip">{q}</a>' for q in ["2012q2", *QUARTERS[::-1]]
        )
    )
    latest = dict.fromkeys(ciks, 3500) | (industries or {})
    for quarter in QUARTERS:
        codes = {QUARTERS[0]: latest, QUARTERS[-1]: older_industries or {}}.get(quarter, {})
        rows = [f"0001\t{ciks[t]}\t{t}\t{code}" for t, code in codes.items() if code is not None]
        with zipfile.ZipFile(folder / INDUSTRIES_FOLDER / f"{quarter}.zip", "w") as z:
            z.writestr(
                "sub.txt", "\n".join(["adsh\tcik\tname\tsic", *rows, "0002\t7777\tNo code\t"])
            )
