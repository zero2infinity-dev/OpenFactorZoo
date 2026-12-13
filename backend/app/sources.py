"""Reading files from the internet, for the data commands only."""

from collections.abc import Callable
from io import BytesIO
from urllib.parse import quote
from urllib.request import urlopen

import pandas as pd


class SourceError(Exception):
    """A source is unavailable, or doesn't hold what we need."""


def fetch(base_url: str, file: str, parse: Callable[[BytesIO], pd.DataFrame]) -> pd.DataFrame:
    try:
        with urlopen(f"{base_url}/{quote(file)}", timeout=60) as response:
            return parse(BytesIO(response.read()))
    except Exception as e:  # network, HTTP and parsing errors all mean the same thing here
        raise SourceError(f"could not read {file}: {e}") from e
