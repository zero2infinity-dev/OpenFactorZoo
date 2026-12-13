# ADR-003: Add pandas, pyarrow and yfinance for the data commands only

- **Status:** proposed
- **Context:** The ready-made returns come as parquet files, which Python can't read without a library. The rebuild sorts thousands of stocks every month. `CLAUDE.md` asks for an ADR before any new dependency.
- **Decision:** Add `pandas` and `pyarrow` in T1 and `yfinance` in T4, in their own `refresh` dependency group in `backend/pyproject.toml`. The web API must not import them. Draw the chart as plain SVG and handle the page addresses in our own code, so the front end gains no dependencies.
- **Consequences:** The web app stays small and starts quickly. `make setup` must install the new group, and the Docker build must skip it. `make refresh` and `make scores` run on the owner's machine, not inside the container.
