"""Small made-up copies of the SEC's files, at the same addresses and with the same layout."""

import io
import json
import zipfile
from pathlib import Path

FACTS_FILE = "Archives/edgar/daily-index/xbrl/companyfacts.zip"
TICKERS_FILE = "files/company_tickers.json"
INDUSTRIES_PAGE = "data-research/sec-markets-data/financial-statement-data-sets"
INDUSTRIES_FILE = "files/dera/financial-statement-data-sets/2013q2.zip"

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
    industries: dict[str, int] | None = None,
    unlisted: list[list[list[dict]]] | None = None,
) -> None:
    """`companies` is each ticker's filings. `unlisted` is filings of companies with no ticker.

    Everyone makes machinery (industry 3500) unless `industries` says otherwise.
    """
    ciks = {ticker: 1000 + i for i, ticker in enumerate(companies)}
    by_cik = {ciks[t]: filings for t, filings in companies.items()}
    by_cik |= {5000 + i: filings for i, filings in enumerate(unlisted or [])}
    for file in (FACTS_FILE, TICKERS_FILE, INDUSTRIES_PAGE, INDUSTRIES_FILE):
        (folder / file).parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(folder / FACTS_FILE, "w") as z:
        for cik, filings in by_cik.items():
            z.writestr(f"CIK{cik:010}.json", json.dumps(company_facts(cik, filings)))
        z.writestr("CIK0000009999.json", "{}")  # some companies have nothing in theirs

    tickers = [{"cik_str": cik, "ticker": t, "title": t} for t, cik in ciks.items()]
    (folder / TICKERS_FILE).write_text(json.dumps(dict(enumerate(tickers))))

    (folder / INDUSTRIES_PAGE).write_text(
        f'<a href="/{INDUSTRIES_FILE.replace("2013q2", "2012q4")}">2012 Q4</a>'
        f'<a href="/{INDUSTRIES_FILE}">2013 Q2</a>'
    )
    rows = [f"0001\t{cik}\t{t}\t{(industries or {}).get(t, 3500)}" for t, cik in ciks.items()]
    table = io.BytesIO()
    with zipfile.ZipFile(table, "w") as z:
        z.writestr("sub.txt", "\n".join(["adsh\tcik\tname\tsic", *rows, "0002\t7777\tNo code\t"]))
    (folder / INDUSTRIES_FILE).write_bytes(table.getvalue())
