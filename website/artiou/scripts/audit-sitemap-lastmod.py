#!/usr/bin/env python3
"""核对 sitemap.xml 的 lastmod 是否早于页面真实内容日期。

expected 取下面两个日期中较晚的一个：

1. 页面 JSON-LD 里的 dateModified（同一文件有多处时取最晚的日期）。
2. 该源文件最近一次「非空白」git 提交的提交者日期（git log --format=%cs）。

空白提交的判定：按 git log 从新到旧列出触及该文件的提交。对每个提交，
把它和第一父提交做

    git diff -w --ignore-blank-lines --quiet <parent> <commit> -- <file>

-w 忽略行内空白（缩进、行尾空格，以及一行有空白另一行没有的情况）。
--ignore-blank-lines 忽略只增删空行的差异。退出码 0 表示这次提交没有
实质改动，继续看更早的提交；退出码 1 才采用该提交的 %cs。
根提交没有父提交，改为与空 tree 比较。

lastmod < expected 记为 STALE，lastmod > 今天记为 FUTURE，源文件不存在记为 MISSING。
存在 STALE、FUTURE 或 MISSING 时退出码为 1。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from urllib.parse import unquote, urlparse

SITE_HOST = "www.artiou.com"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
JSONLD_RE = re.compile(
    r"<script\b[^>]*type\s*=\s*[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
DATE_MODIFIED_RE = re.compile(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})')
ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    match = ISO_DATE_RE.search(value.strip())
    if not match:
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None


def source_for_loc(site_root: Path, loc: str) -> Path | None:
    """https://www.artiou.com/en/x/ -> <site_root>/en/x/index.html。"""
    parsed = urlparse(loc.strip())
    if parsed.scheme != "https" or parsed.netloc != SITE_HOST:
        return None
    path = unquote(parsed.path) or "/"
    relative = path.lstrip("/") + "index.html" if path.endswith("/") else path.lstrip("/")
    if not relative:
        relative = "index.html"
    root = site_root.resolve()
    candidate = (site_root / relative).resolve()
    if candidate != root and root not in candidate.parents:
        return None
    return candidate


def _collect_date_modified(node: object, found: list[date]) -> None:
    if isinstance(node, dict):
        value = node.get("dateModified")
        if isinstance(value, str):
            parsed = parse_iso_date(value)
            if parsed:
                found.append(parsed)
        for child in node.values():
            _collect_date_modified(child, found)
    elif isinstance(node, list):
        for child in node:
            _collect_date_modified(child, found)


def jsonld_date_modified(html: str) -> date | None:
    dates: list[date] = []
    for body in JSONLD_RE.findall(html):
        body = body.strip()
        try:
            data = json.loads(body)
        except json.JSONDecodeError:
            for match in DATE_MODIFIED_RE.finditer(body):
                parsed = parse_iso_date(match.group(1))
                if parsed:
                    dates.append(parsed)
            continue
        _collect_date_modified(data, dates)
    return max(dates) if dates else None


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        capture_output=True,
        text=True,
    )


def _diff_has_substance(repo: Path, base: str, sha: str, relpath: str) -> bool:
    diff = _git(
        repo,
        "diff",
        "-w",
        "--ignore-blank-lines",
        "--quiet",
        base,
        sha,
        "--",
        relpath,
        check=False,
    )
    if diff.returncode > 1:
        detail = (diff.stderr or diff.stdout).strip()
        raise RuntimeError(f"git diff failed for {sha}:{relpath}: {detail}")
    return diff.returncode == 1


def substantive_git_date(repo: Path, relpath: str) -> date | None:
    """最近一次非空白提交的 %cs。没有提交时返回 None。"""
    log = _git(repo, "log", "--format=%H %cs", "--", relpath)
    empty_tree: str | None = None
    for line in log.stdout.splitlines():
        sha, raw_date = line.split(maxsplit=1)
        parent = _git(repo, "rev-parse", "-q", "--verify", f"{sha}^", check=False)
        if parent.returncode == 0:
            base = f"{sha}^"
        else:
            if empty_tree is None:
                empty_tree = _git(repo, "hash-object", "-t", "tree", "/dev/null").stdout.strip()
            base = empty_tree
        if _diff_has_substance(repo, base, sha, relpath):
            parsed = parse_iso_date(raw_date)
            if parsed is None:
                raise RuntimeError(f"unparseable commit date {raw_date!r} for {sha}")
            return parsed
    return None


def repo_root_of(start: Path) -> Path:
    proc = _git(start, "rev-parse", "--show-toplevel")
    return Path(proc.stdout.strip())


def _display_path(path: Path | None, repo_root: Path) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def classify(lastmod: date | None, expected: date | None, today: date, missing: bool) -> str:
    if missing:
        return "MISSING"
    if lastmod is not None and lastmod > today:
        return "FUTURE"
    if expected is not None and (lastmod is None or lastmod < expected):
        return "STALE"
    return "OK"


def load_sitemap_entries(sitemap: Path) -> list[tuple[str, str | None]]:
    root = ET.parse(sitemap).getroot()
    entries: list[tuple[str, str | None]] = []
    for node in root.findall("sm:url", SITEMAP_NS):
        loc = (node.findtext("sm:loc", default="", namespaces=SITEMAP_NS) or "").strip()
        if not loc:
            continue
        lastmod = (node.findtext("sm:lastmod", default="", namespaces=SITEMAP_NS) or "").strip()
        entries.append((loc, lastmod or None))
    return entries


def audit(sitemap: Path, site_root: Path, repo_root: Path, today: date | None = None) -> dict:
    today = today or date.today()
    rows: list[dict] = []
    for loc, lastmod_raw in load_sitemap_entries(sitemap):
        source = source_for_loc(site_root, loc)
        lastmod = parse_iso_date(lastmod_raw)
        missing = source is None or not source.is_file()
        jsonld: date | None = None
        git_date: date | None = None
        if source is not None and source.is_file():
            html = source.read_text(encoding="utf-8")
            jsonld = jsonld_date_modified(html)
            relpath = source.resolve().relative_to(repo_root.resolve()).as_posix()
            git_date = substantive_git_date(repo_root, relpath)
        candidates = [item for item in (jsonld, git_date) if item is not None]
        expected = max(candidates) if candidates else None
        status = classify(lastmod, expected, today, missing)
        rows.append(
            {
                "loc": loc,
                "source": _display_path(source, repo_root),
                "lastmod": lastmod.isoformat() if lastmod else lastmod_raw,
                "expected": expected.isoformat() if expected else None,
                "jsonld": jsonld.isoformat() if jsonld else None,
                "git": git_date.isoformat() if git_date else None,
                "status": status,
            }
        )
    counts = {"urls": len(rows), "ok": 0, "stale": 0, "future": 0, "missing": 0}
    for row in rows:
        key = {"OK": "ok", "STALE": "stale", "FUTURE": "future", "MISSING": "missing"}.get(row["status"])
        if key:
            counts[key] += 1
    return {
        "today": today.isoformat(),
        "sitemap": str(sitemap),
        "summary": counts,
        "entries": rows,
    }


def render_table(report: dict) -> str:
    headers = ["status", "lastmod", "expected", "jsonld", "git", "loc"]
    body = [
        [
            row["status"],
            row["lastmod"] or "-",
            row["expected"] or "-",
            row["jsonld"] or "-",
            row["git"] or "-",
            row["loc"],
        ]
        for row in report["entries"]
    ]
    widths = [len(header) for header in headers]
    for cells in body:
        for index, cell in enumerate(cells):
            widths[index] = max(widths[index], len(cell))

    def format_row(cells: list[str]) -> str:
        return "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(cells))

    lines = [format_row(headers), format_row(["-" * width for width in widths])]
    lines.extend(format_row(cells) for cells in body)
    summary = report["summary"]
    lines.append(
        "summary: "
        f"urls={summary['urls']} ok={summary['ok']} stale={summary['stale']} "
        f"future={summary['future']} missing={summary['missing']}"
    )
    return "\n".join(lines)


def exit_code(report: dict) -> int:
    summary = report["summary"]
    if summary["stale"] or summary["future"] or summary["missing"]:
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    script_dir = Path(__file__).resolve().parent
    default_site = script_dir.parent
    parser = argparse.ArgumentParser(description="Audit sitemap lastmod against page content dates.")
    parser.add_argument("--site-root", type=Path, default=default_site)
    parser.add_argument("--sitemap", type=Path, default=None)
    parser.add_argument("--json", action="store_true", help="Print the report as JSON.")
    args = parser.parse_args(argv)
    site_root = args.site_root.resolve()
    sitemap = (args.sitemap or (site_root / "sitemap.xml")).resolve()
    if not sitemap.is_file():
        print(f"sitemap not found: {sitemap}", file=sys.stderr)
        return 1
    report = audit(sitemap, site_root, repo_root_of(site_root))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_table(report))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
