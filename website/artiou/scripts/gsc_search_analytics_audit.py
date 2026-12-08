#!/usr/bin/env python3
"""Capture comparable Artiou Search Analytics totals by dimension and data state."""
from __future__ import annotations
import argparse, datetime as dt, json, os, subprocess, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

PROPERTY = "sc-domain:artiou.com"
API = "https://searchconsole.googleapis.com/webmasters/v3"
DEFAULT_START_DATE = "2026-08-10"
DEFAULT_END_DATE = "2026-09-06"
DEFAULT_REVISION = "2026-12-08: added property total and reporting baseline; raw rows omitted from repo copy"
DIMENSIONS = {
    "page": ["page"],
    "query": ["query"],
    "query_page": ["query", "page"],
}
INTERPRETATION = "Search Analytics dimension totals are separate aggregates. Query/query×page can omit anonymized queries and therefore must not be treated as a site total or used alone for CTR conclusions; site-level totals use the property total (no dimensions), page dimension for page-level analysis, query/query×page for opportunity analysis only."
REPORTING_BASELINE = "Site-level clicks/impressions in weekly reports: property total (no dimensions). This is what artiou weekly reports have used since 2026-10-31 (based on a 2026-10-01..10-28 diagnostic that found page impressions exceed property by +73 while clicks reconcile). Page-level analysis: page dimension with exact-page filters. Query and query×page: opportunity/coverage analysis only; never summed with page/property and never used to derive CTR."
LIMITATIONS = ["No Search Console UI session was available to independently read the UI total in this run.", "CTR is computed only from returned aggregate rows; no zero-click dimension is used to infer CTR.", "The API response is sampled/thresholded by Google and dimensional totals are not additive across dimensions."]

def token() -> str:
    return subprocess.check_output(["gcloud", "auth", "application-default", "print-access-token", "--quiet"], text=True, stderr=subprocess.DEVNULL, timeout=30).strip()

def query(tok: str, body: dict) -> dict:
    url = f"{API}/sites/{urllib.parse.quote(PROPERTY, safe='')}/searchAnalytics/query"
    headers = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    quota_project = os.environ.get("GSC_QUOTA_PROJECT")
    if quota_project:
        headers["x-goog-user-project"] = quota_project
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code}: {e.read().decode(errors='replace')}") from e

def metrics(rows: list[dict]) -> dict:
    clicks = float(sum(float(r.get("clicks", 0)) for r in rows))
    impressions = float(sum(float(r.get("impressions", 0)) for r in rows))
    return {"row_count": len(rows), "clicks": int(clicks) if clicks == int(clicks) else clicks, "impressions": int(impressions) if impressions == int(impressions) else impressions, "ctr": clicks / impressions if impressions else None, "position_weighted_by_impressions": (sum(float(r.get("position", 0))*float(r.get("impressions", 0)) for r in rows)/impressions if impressions else None)}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="website/artiou/docs")
    ap.add_argument("--delay", type=float, default=1.0)
    ap.add_argument("--start-date", default=DEFAULT_START_DATE, help="Start date (inclusive), default 2026-08-10")
    ap.add_argument("--end-date", default=DEFAULT_END_DATE, help="End date (inclusive), default 2026-09-06")
    ap.add_argument("--include-raw", action="store_true", help="Include raw API rows in JSON output")
    ap.add_argument("--revision", default=DEFAULT_REVISION, help="Revision note for JSON output")
    args = ap.parse_args()
    start_date = args.start_date
    end_date = args.end_date
    generated = dt.datetime.now(dt.timezone.utc)
    tok = token()
    results = {}
    request_template = {"startDate": start_date, "endDate": end_date, "searchType": "web", "rowLimit": 25000, "dimensionFilterGroups": []}
    for state in ["final", "all"]:
        results[state] = {}
        body = {**request_template, "dataState": state.upper(), "dimensions": []}
        first = query(tok, body)
        time.sleep(args.delay)
        second = query(tok, body)
        rows = second.get("rows", [])
        if not rows:
            entry = {"request": body, "metrics": None, "identical": None, "note": "not read"}
        else:
            entry = {"request": body, "metrics": metrics(rows), "identical": first == second}
            if args.include_raw:
                entry["first"] = {"metrics": metrics(first.get("rows", [])), "raw": first}
                entry["second"] = {"metrics": metrics(rows), "raw": second}
        results[state]["property"] = entry
        time.sleep(args.delay)
        for name, dims in DIMENSIONS.items():
            body = {**request_template, "dataState": state.upper(), "dimensions": dims}
            first = query(tok, body)
            time.sleep(args.delay)
            second = query(tok, body)
            entry = {"request": body, "metrics": metrics(second.get("rows", [])), "identical": first == second}
            if args.include_raw:
                entry["first"] = {"metrics": metrics(first.get("rows", [])), "raw": first}
                entry["second"] = {"metrics": metrics(second.get("rows", [])), "raw": second}
            results[state][name] = entry
            time.sleep(args.delay)
    audit = {
        "generatedAt": generated.isoformat().replace("+00:00", "Z"),
        "property": PROPERTY,
        "window": {"startDate": start_date, "endDate": end_date},
        "commonParameters": {"searchType": "web", "rowLimit": 25000, "dimensionFilterGroups": [], "filters": "none"},
        "interpretation": INTERPRETATION,
        "limitations": LIMITATIONS,
        "reportingBaseline": REPORTING_BASELINE,
        "revision": args.revision,
        "results": results
    }
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    stem = f"artiou_gsc_search_analytics_audit_{start_date}_{end_date}"
    jp = out/(stem+".json"); mp = out/(stem+".md")
    jp.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# Artiou GSC Search Analytics dimension audit — {start_date} to {end_date}", "", "## Scope and fixed request parameters", "", f"- Property: `{PROPERTY}`", f"- Window: `{start_date}` — `{end_date}` (inclusive)", "- `searchType`: `web`; `rowLimit`: `25000`; filters: none; `dataState`: `FINAL` and `ALL`.", "- Each state/dimension was requested twice with a short delay; `identical` is recorded in JSON.", "", "## Results", "", "| dataState | dimension | rows | clicks | impressions | CTR | repeated response |", "|---|---|---:|---:|---:|---:|---|"]
    for state in ["final", "all"]:
        x = results[state]["property"]; m = x["metrics"]
        if m is None:
            lines.append(f"| {state.upper()} | property | not read | — | — | — | — |")
        else:
            ctr = "—" if m["ctr"] is None else f"{m['ctr']:.4%}"
            ident = "—" if x["identical"] is None else ("yes" if x["identical"] else "no")
            lines.append(f"| {state.upper()} | property | {m['row_count']} | {m['clicks']} | {m['impressions']} | {ctr} | {ident} |")
        for name in DIMENSIONS:
            x = results[state][name]; m = x["metrics"]
            if name in ("query", "query_page"):
                ctr = "—"
            else:
                ctr = "—" if m["ctr"] is None else f"{m['ctr']:.4%}"
            ident = "—" if x["identical"] is None else ("yes" if x["identical"] else "no")
            lines.append(f"| {state.upper()} | {name} | {m['row_count']} | {m['clicks']} | {m['impressions']} | {ctr} | {ident} |")
    prop_m = results["final"].get("property", {}).get("metrics")
    page_m = results["final"].get("page", {}).get("metrics")
    if prop_m is not None and page_m is not None:
        imp_diff = page_m["impressions"] - prop_m["impressions"]
        click_diff = page_m["clicks"] - prop_m["clicks"]
        imp_sign = "+" if imp_diff >= 0 else ""
        click_sign = "+" if click_diff >= 0 else ""
        residual_note = f"- Residual note: in this window page impressions exceed property by {imp_sign}{int(imp_diff)} ({page_m['impressions']:,} vs {prop_m['impressions']:,}); clicks {'reconcile' if click_diff == 0 else f'differ by {click_sign}{int(click_diff)}'} ({page_m['clicks']} {'=' if click_diff == 0 else 'vs'} {prop_m['clicks']}). Record residuals, do not normalize."
    else:
        residual_note = "- Residual note: property metrics not read; residual cannot be computed."
    lines += ["", "## Interpretation", "", audit["interpretation"], "", "- Do not sum or substitute query/query×page for the page total: Google Search Console anonymizes/thresholds some query data, so a zero-click query aggregate alongside page clicks is a reporting-dimension discrepancy, not evidence that the pages had no clicks.", "", "## Reporting baseline", "", "- Site-level clicks/impressions in weekly reports: property total (no dimensions). This is what artiou weekly reports have used since 2026-10-31 (based on a 2026-10-01..10-28 diagnostic that found page impressions exceed property by +73 while clicks reconcile).", "- Page-level analysis: page dimension with exact-page filters.", "- Query and query×page: opportunity/coverage analysis only; never summed with page/property and never used to derive CTR.", residual_note, "", "## Limitations", "", *[f"- {x}" for x in LIMITATIONS], "", f"Raw JSON: `{jp}` (repo copy omits raw rows; rerun the script with --include-raw for row-level data)", ""]
    mp.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"json": str(jp), "markdown": str(mp), "summary": {s: {d: results[s][d]["metrics"] for d in ["property"] + list(DIMENSIONS)} for s in results}}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    raise SystemExit(main())
