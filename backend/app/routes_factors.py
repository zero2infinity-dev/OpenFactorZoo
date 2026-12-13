from fastapi import APIRouter, HTTPException

from .db import connect
from .verdicts import compare, faded_warning, recent_average, reliability_note, sentence

router = APIRouter(prefix="/api/factors")

# The source only gives abbreviations.
JOURNALS = {
    "AR": "The Accounting Review",
    "FAJ": "Financial Analysts Journal",
    "JAE": "Journal of Accounting and Economics",
    "JAR": "Journal of Accounting Research",
    "JEmpFin": "Journal of Empirical Finance",
    "JF": "Journal of Finance",
    "JFE": "Journal of Financial Economics",
    "JFM": "Journal of Financial Markets",
    "JFQA": "Journal of Financial and Quantitative Analysis",
    "RAS": "Review of Accounting Studies",
    "RFS": "Review of Financial Studies",
}


@router.get("")
def list_factors() -> dict:
    with connect() as conn:
        latest = conn.execute(
            "SELECT data_through, finished_at FROM refreshes ORDER BY id DESC LIMIT 1"
        ).fetchone()
        rows = conn.execute(
            """
            SELECT f.slug, f.name, f.group_name AS "group", f.pub_year,
                   r.before_avg, r.after_avg, r.kept, r.verdict, r.reliability
            FROM factors f JOIN results r USING (slug)
            ORDER BY CASE r.verdict
                         WHEN 'alive' THEN 1 WHEN 'weakened' THEN 2 WHEN 'unclear' THEN 3 ELSE 4
                     END,
                     r.kept DESC
            """
        ).fetchall()
    return {
        "data_through": latest["data_through"] if latest else None,
        "refreshed_at": latest["finished_at"] if latest else None,
        "factors": [dict(r) for r in rows],
    }


@router.get("/{slug}")
def get_factor(slug: str) -> dict:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT f.slug, f.name, f.group_name AS "group", f.summary, f.caveat, f.authors,
                   f.journal, f.pub_year, f.sample_start_year, f.copy_quality, r.before_avg,
                   r.after_avg, r.after_low, r.after_high, r.kept, r.before_months, r.after_months,
                   r.verdict, r.reliability, r.missing_pct
            FROM factors f JOIN results r USING (slug)
            WHERE f.slug = ?
            """,
            (slug,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Factor not found")
        # Months before the paper's sample don't count towards the verdict, so leave them out.
        months = conn.execute(
            "SELECT source, month, ret_pct FROM returns WHERE slug = ? AND month >= ? "
            "ORDER BY source, month",
            (slug, f"{row['sample_start_year']}-01"),
        ).fetchall()
    returns: dict[str, list[dict]] = {}
    for m in months:
        returns.setdefault(m["source"], []).append({"month": m["month"], "ret_pct": m["ret_pct"]})
    by_month = {
        source: {m["month"]: m["ret_pct"] for m in monthly} for source, monthly in returns.items()
    }
    recent_avg = recent_average(by_month["ready_made"], row["pub_year"])
    rebuild = compare(by_month.get("rebuild", {}), by_month["ready_made"])
    return dict(row) | {
        "journal": JOURNALS.get(row["journal"], row["journal"]),
        "verdict_sentence": sentence(
            row["verdict"], row["pub_year"], row["before_avg"], row["after_avg"]
        ),
        "recent_avg": recent_avg,
        "faded_warning": faded_warning(row["verdict"], row["before_avg"], recent_avg),
        "reliability_note": reliability_note(
            row["reliability"], row["copy_quality"], rebuild, row["missing_pct"]
        ),
        "rebuild": rebuild,
        "returns": returns,
    }
