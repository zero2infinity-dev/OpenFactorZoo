# Tasks: OpenFactorZoo

One task = one vertical slice (API + UI + tests) that can merge on its own. Order matters.

| ID | Slice | Covers | Status |
| --- | --- | --- | --- |
| T1 | Verdicts on a scoreboard: catalogue, `make refresh` for the ready-made returns, verdict rule, list API, basic table, empty state | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-14 | done |
| T2 | Factor page: detail API, chart with the publication line, numbers, verdict sentence, paper | AC-10, AC-11, AC-12, AC-13 | done |
| T3 | Trust and browsing: reliability notes, caveats, faded warning, method page, credit footer, sorting, filtering, phone layout | AC-8, AC-9, AC-15, AC-16, AC-17, AC-18, AC-40 | done |
| T4 | Rebuild the three factors that need only prices, with the second chart line, correlation and both averages | AC-19, AC-20, AC-21, AC-22, AC-23, AC-41 | done |
| T5 | Rebuild the ten factors that use company accounts or share counts, with the missing-company count | AC-24, AC-25, AC-26, AC-27, AC-42, AC-43, AC-44, AC-45, AC-46, AC-47 | done |
| T6 | Compare stocks: `make scores`, factor scores and combined score, compare API and page, warnings | AC-28, AC-29, AC-30, AC-31, AC-32, AC-33, AC-34, AC-35, AC-36, AC-37, AC-38, AC-39 | done |

Notes
- The site is complete and useful after T3. T4 and T5 add our own evidence, and T6 needs both.
- Tests never use the network. They run on small made-up files in `backend/tests/fixtures/`.
- Browser tests need data, so T1 changes `frontend/playwright.config.ts` to fill its throwaway database from those files. Leave `smoke.spec.ts` as it is.
- `ac-check`, part of `make verify`, needs a test for every criterion in tasks marked `done`, and every criterion in the spec to belong to a task. Mark a task `done` before its final `make verify`.
- T5 needs `SEC_USER_AGENT` from the owner.
