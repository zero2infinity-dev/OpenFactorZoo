from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException

from .db import connect
from .scoring import FIGURES, add_combined_scores, is_stale, unusable, weights

router = APIRouter(prefix="/api/compare")


def chosen_tickers(text: str) -> list[str]:
    """Yahoo's tickers, such as BRK-B, once each."""
    tickers = [t.strip().upper().replace(".", "-") for t in text.split(",")]
    chosen = list(dict.fromkeys(t for t in tickers if t))
    if len(chosen) < 2:
        raise HTTPException(422, "Enter at least two different tickers.")
    if len(chosen) > 5:
        raise HTTPException(422, "Enter five tickers at most.")
    return chosen


def either(tickers: list[str]) -> str:
    """["V", "MA", "KO"] -> "V, MA or KO"."""
    *others, last = tickers
    return f"{', '.join(others)} or {last}" if others else last


def read_stocks(conn, chosen: list[str]) -> list[dict]:
    """The chosen stocks, in that order, with their score on each factor they have data for."""
    marks = ", ".join("?" * len(chosen))
    stocks = {
        row["ticker"]: dict(row) | {"scores": {}}
        for row in conn.execute(
            f"SELECT ticker, company, price FROM stocks WHERE ticker IN ({marks})", chosen
        )
    }
    if unknown := [t for t in chosen if t not in stocks]:
        raise HTTPException(
            422,
            f"We don't score {either(unknown)}. We cover companies listed on NYSE, Nasdaq "
            "and NYSE American, but not funds or depositary receipts.",
        )
    for row in conn.execute(
        f"SELECT ticker, slug, raw_value, score FROM scores WHERE ticker IN ({marks})", chosen
    ):
        stocks[row["ticker"]]["scores"][row["slug"]] = {
            "raw_value": row["raw_value"],
            "score": row["score"],
        }
    return [stocks[t] for t in chosen]


def read_factors(conn, stocks: list[dict]) -> list[dict]:
    """All 50 factors, with their weight in the combined score or why they aren't in it."""
    scored = {row["slug"] for row in conn.execute("SELECT DISTINCT slug FROM scores")}
    factors, used = [], {}
    for row in conn.execute(
        """
        SELECT f.slug, f.name, f.group_name, r.verdict, r.reliability, r.kept,
               r.rebuild_corr IS NOT NULL AS rebuilt
        FROM factors f JOIN results r USING (slug)
        ORDER BY f.rowid
        """
    ):
        slug = row["slug"]
        factor = {"slug": slug, "name": row["name"], "group": row["group_name"], "left_out": None}
        # A refresh can change this after the scores were worked out, so having scores isn't enough.
        reason = unusable(row["verdict"], row["rebuilt"], row["reliability"])
        if reason or slug not in scored:
            factor |= dict.fromkeys(("figure", "favours", "unit"))
            factor["left_out"] = reason or "Not in the latest scores"
        else:
            factor |= FIGURES[slug]._asdict()
            if without := [s["ticker"] for s in stocks if slug not in s["scores"]]:
                factor["left_out"] = f"No data for {either(without)}"
            else:
                used[slug] = (row["group_name"], row["kept"])
        factors.append(factor)
    weight = weights(used)
    return [f | {"used": f["slug"] in used, "weight": weight.get(f["slug"])} for f in factors]


@router.get("")
def compare_stocks(tickers: str = "") -> dict:
    with connect() as conn:
        run = conn.execute("SELECT price_date FROM score_runs ORDER BY id DESC LIMIT 1").fetchone()
        if run is None:
            raise HTTPException(409, "No scores yet. Run make scores.")
        stocks = read_stocks(conn, chosen_tickers(tickers))
        factors = read_factors(conn, stocks)
    shown = {f["slug"] for f in factors if f["figure"]}
    for stock in stocks:
        stock["scores"] = {slug: s for slug, s in stock["scores"].items() if slug in shown}
    return {
        "price_date": run["price_date"],
        "stale": is_stale(run["price_date"], datetime.now(UTC)),
        "factors": factors,
        "stocks": add_combined_scores(stocks, factors),
    }
