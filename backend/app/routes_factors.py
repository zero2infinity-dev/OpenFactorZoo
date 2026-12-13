from fastapi import APIRouter

from .db import connect

router = APIRouter(prefix="/api/factors")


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
