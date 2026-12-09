#!/usr/bin/env python3
"""核对 sitemap.xml 的 lastmod 是否早于页面真实内容日期。

expected 取下面两个日期里较晚的一个：

1. 页面 JSON-LD 里的 dateModified（同一文件有多处时取最晚的日期）。
2. 该源文件最近一次「可见正文」有变化的 git 提交的提交者日期（git log --format=%cs）。

可见正文：用 html.parser 解析 HTML，丢掉 head/script/style/noscript/template/svg/nav/header/footer
及其内容，去掉其余标签，反转义 HTML 实体，再把连续空白折成一个空格。
一次提交算数，仅当该文件在这次提交和它的第一父提交之间可见正文不同。
根提交没有父提交时，与空正文比较，不和空 tree 做 git diff。
若某个提交没有父提交，且 git rev-parse --is-shallow-repository 为 true，
向 stderr 打印 “shallow clone: full git history required” 并以退出码 2 结束。

lastmod < expected 记为 STALE，lastmod > 今天记为 FUTURE，源文件不存在记为 MISSING。
存在 STALE、FUTURE 或 MISSING 时退出码为 1。
同一个提交决定了 5 个及以上 URL 的 expected 时，在摘要里打印 WARNING。
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import date
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple
from urllib.parse import unquote, urlparse

SITE_HOST = "www.artiou.com"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
SHALLOW_MESSAGE = "shallow clone: full git history required"
DROP_TAGS = {"head", "script", "style", "noscript", "template", "svg", "nav", "header", "footer"}
JSONLD_RE = re.compile(
    r"<script\b[^>]*type\s*=\s*[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
    re.IGNORECASE | re.DOTALL,
)
DATE_MODIFIED_RE = re.compile(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})')
ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
WHITESPACE_RE = re.compile(r"\s+")
WARNING_MIN_URLS = 5

_SHALLOW: dict[str, bool] = {}
_VISIBLE_AT: dict[tuple[str, str, str], str] = {}


class ShallowHistoryError(Exception):
    """浅克隆缺少父提交，无法判断可见正文是否变化。"""


class VisibleCommit(NamedTuple):
    day: date
    sha: str


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in DROP_TAGS:
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in DROP_TAGS and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if self._skip == 0:
            self._parts.append(data)

    def text(self) -> str:
        raw = unescape("".join(self._parts))
        return WHITESPACE_RE.sub(" ", raw).strip()


def visible_text(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    parser.close()
    return parser.text()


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
        encoding="utf-8",
        errors="replace",
    )


def _is_shallow(repo: Path) -> bool:
    key = str(repo.resolve())
    cached = _SHALLOW.get(key)
    if cached is None:
        proc = _git(repo, "rev-parse", "--is-shallow-repository")
        cached = proc.stdout.strip() == "true"
        _SHALLOW[key] = cached
    return cached


def _file_at(repo: Path, sha: str, relpath: str) -> str:
    key = (str(repo.resolve()), sha, relpath)
    cached = _VISIBLE_AT.get(key)
    if cached is None:
        proc = _git(repo, "show", f"{sha}:{relpath}", check=False)
        html = proc.stdout if proc.returncode == 0 else ""
        cached = visible_text(html)
        _VISIBLE_AT[key] = cached
    return cached


def _first_parent(repo: Path, sha: str) -> str | None:
    """返回第一父提交。没有父提交时，浅克隆直接失败，完整仓库返回 None。"""
    parent = _git(repo, "rev-parse", "-q", "--verify", f"{sha}^", check=False)
    if parent.returncode != 0:
        if _is_shallow(repo):
            raise ShallowHistoryError(SHALLOW_MESSAGE)
        return None
    return parent.stdout.strip()


def substantive_git_date(repo: Path, relpath: str) -> VisibleCommit | None:
    """最近一次可见正文发生变化的提交。没有这样的提交时返回 None。"""
    log = _git(repo, "log", "--format=%H %cs", "--", relpath)
    for line in log.stdout.splitlines():
        sha, raw_date = line.split(maxsplit=1)
        parent = _first_parent(repo, sha)
        current = _file_at(repo, sha, relpath)
        previous = "" if parent is None else _file_at(repo, parent, relpath)
        if current == previous:
            continue
        parsed = parse_iso_date(raw_date)
        if parsed is None:
            raise RuntimeError(f"unparseable commit date {raw_date!r} for {sha}")
        return VisibleCommit(parsed, sha)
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


def choose_basis(jsonld: date | None, git_date: date | None) -> str | None:
    if git_date is not None and (jsonld is None or git_date >= jsonld):
        return "visible-content"
    if jsonld is not None:
        return "jsonld"
    return None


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


def _warnings(rows: list[dict]) -> list[str]:
    counts: Counter[str] = Counter()
    dates: dict[str, str] = {}
    for row in rows:
        sha = row.get("commit")
        if row.get("basis") == "visible-content" and sha and row.get("git"):
            counts[sha] += 1
            dates[sha] = row["git"]
    warnings: list[str] = []
    for sha, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        if count >= WARNING_MIN_URLS:
            warnings.append(
                f"WARNING: commit {sha} ({dates[sha]}) determines the expected date for {count} URLs"
            )
    return warnings


def audit(sitemap: Path, site_root: Path, repo_root: Path, today: date | None = None) -> dict:
    today = today or date.today()
    rows: list[dict] = []
    for loc, lastmod_raw in load_sitemap_entries(sitemap):
        source = source_for_loc(site_root, loc)
        lastmod = parse_iso_date(lastmod_raw)
        missing = source is None or not source.is_file()
        jsonld: date | None = None
        git_commit: VisibleCommit | None = None
        if source is not None and source.is_file():
            html = source.read_text(encoding="utf-8")
            jsonld = jsonld_date_modified(html)
            relpath = source.resolve().relative_to(repo_root.resolve()).as_posix()
            git_commit = substantive_git_date(repo_root, relpath)
        git_date = git_commit.day if git_commit else None
        candidates = [item for item in (jsonld, git_date) if item is not None]
        expected = max(candidates) if candidates else None
        basis = choose_basis(jsonld, git_date)
        status = classify(lastmod, expected, today, missing)
        rows.append(
            {
                "loc": loc,
                "source": _display_path(source, repo_root),
                "lastmod": lastmod.isoformat() if lastmod else lastmod_raw,
                "expected": expected.isoformat() if expected else None,
                "basis": basis,
                "jsonld": jsonld.isoformat() if jsonld else None,
                "git": git_date.isoformat() if git_date else None,
                "commit": git_commit.sha if git_commit and basis == "visible-content" else None,
                "status": status,
            }
        )
    counts = {"urls": len(rows), "ok": 0, "stale": 0, "future": 0, "missing": 0}
    for row in rows:
        key = {"OK": "ok", "STALE": "stale", "FUTURE": "future", "MISSING": "missing"}.get(row["status"])
        if key:
            counts[key] += 1
    warnings = _warnings(rows)
    return {
        "today": today.isoformat(),
        "sitemap": str(sitemap),
        "summary": counts,
        "warnings": warnings,
        "entries": rows,
    }


def render_table(report: dict) -> str:
    headers = ["status", "lastmod", "expected", "basis", "jsonld", "git", "loc"]
    body = [
        [
            row["status"],
            row["lastmod"] or "-",
            row["expected"] or "-",
            row.get("basis") or "-",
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
    lines.extend(report.get("warnings") or [])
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
    try:
        report = audit(sitemap, site_root, repo_root_of(site_root))
    except ShallowHistoryError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_table(report))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
