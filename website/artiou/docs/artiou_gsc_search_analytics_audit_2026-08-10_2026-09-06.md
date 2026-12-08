# Artiou GSC Search Analytics dimension audit — 2026-08-10 to 2026-09-06

## Scope and fixed request parameters

- Property: `sc-domain:artiou.com`
- Window: `2026-08-10` — `2026-09-06` (inclusive)
- `searchType`: `web`; `rowLimit`: `25000`; filters: none; `dataState`: `FINAL` and `ALL`.
- Each state/dimension was requested twice with a short delay; `identical` is recorded in JSON.

## Results

| dataState | dimension | rows | clicks | impressions | CTR | repeated response |
|---|---|---:|---:|---:|---:|---|
| FINAL | property | 1 | 10 | 3243 | 0.3084% | — |
| FINAL | page | 99 | 10 | 3259 | 0.3068% | yes |
| FINAL | query | 320 | 0 | 1922 | 0.0000% | yes |
| FINAL | query_page | 322 | 0 | 1922 | 0.0000% | yes |
| ALL | page | 99 | 10 | 3259 | 0.3068% | yes |
| ALL | query | 320 | 0 | 1922 | 0.0000% | yes |
| ALL | query_page | 322 | 0 | 1922 | 0.0000% | yes |

## Interpretation

Search Analytics dimension totals are separate aggregates. Query/query×page can omit anonymized queries and therefore must not be treated as a site total or used alone for CTR conclusions; page is the selected site-level reporting baseline for this audit, while UI totals may differ by product/reporting pipeline and should be recorded separately when available.

- Do not sum or substitute query/query×page for the page total: Google Search Console anonymizes/thresholds some query data, so a zero-click query aggregate alongside page clicks is a reporting-dimension discrepancy, not evidence that the pages had no clicks.

## Reporting baseline (updated 2026-12-08)

- Site-level clicks/impressions in weekly reports: property total (no dimensions). This is what artiou weekly reports have used since 2026-10-31 (based on a 2026-10-01..10-28 diagnostic that found page impressions exceed property by +73 while clicks reconcile).
- Page-level analysis: page dimension with exact-page filters.
- Query and query×page: opportunity/coverage analysis only; never summed with page/property and never used to derive CTR.
- Residual note: in this window page impressions exceed property by +16 (3,259 vs 3,243); clicks reconcile (10 = 10). Record residuals, do not normalize.

## Limitations

- No Search Console UI session was available to independently read the UI total in this run.
- CTR is computed only from returned aggregate rows; no zero-click dimension is used to infer CTR.
- The API response is sampled/thresholded by Google and dimensional totals are not additive across dimensions.

Raw JSON: `website/artiou/docs/artiou_gsc_search_analytics_audit_2026-08-10_2026-09-06.json` (repo copy omits raw rows; rerun the script with --include-raw for row-level data)
