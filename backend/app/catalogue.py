import csv
from pathlib import Path


def load_catalogue() -> list[dict[str, str]]:
    """The 50 factors we score, with names, groups and summaries in plain English."""
    with open(Path(__file__).with_name("catalogue.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
