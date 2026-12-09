#!/usr/bin/env python3
"""audit-sitemap-lastmod.py 的测试。合成仓库覆盖规则，真实 sitemap 做回归。"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

SCRIPT = Path(__file__).with_name("audit-sitemap-lastmod.py")
REPO = SCRIPT.resolve().parents[3]
SITE = REPO / "website" / "artiou"

HUBS = (
    "https://www.artiou.com/en/",
    "https://www.artiou.com/zh/",
    "https://www.artiou.com/fr/",
)
CONTENT_SLUGS = (
    "paris-museum-guide",
    "louvre-first-time-visitor-guide",
    "musee-orsay-guide",
    "mona-lisa-guide",
    "winged-victory-samothrace-guide",
    "venus-de-milo-guide",
    "monet-water-lilies-guide",
)


def load_audit():
    spec = importlib.util.spec_from_file_location("audit_sitemap_lastmod", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


audit = load_audit()


def git(repo: Path, *args: str, when: str | None = None) -> None:
    env = os.environ.copy()
    env["GIT_AUTHOR_NAME"] = "Audit Test"
    env["GIT_AUTHOR_EMAIL"] = "audit@example.com"
    env["GIT_COMMITTER_NAME"] = "Audit Test"
    env["GIT_COMMITTER_EMAIL"] = "audit@example.com"
    if when:
        env["GIT_AUTHOR_DATE"] = when
        env["GIT_COMMITTER_DATE"] = when
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True, env=env)


def init_repo(repo: Path) -> None:
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "audit@example.com")
    git(repo, "config", "user.name", "Audit Test")


def rev_parse(repo: Path, revision: str) -> str:
    return subprocess.check_output(["git", "rev-parse", revision], cwd=repo, text=True).strip()


PAGE = """<!DOCTYPE html>
<html>
<head>
  <title>Chrome</title>
  <link rel="alternate" hreflang="x-default" href="https://www.artiou.com/zh/" />
  <script src="app.js"></script>
  <script>document.querySelectorAll("[data-umami-event]").forEach(function (node) { node.addEventListener("click", function () {}); });</script>
  <script type="application/ld+json">{"dateModified":"%s"}</script>
</head>
<body>
  <header>Artiou</header>
  <nav>Home</nav>
  <main>
    <h1>Paris museums</h1>
    <p>%s</p>
  </main>
  <footer>Privacy</footer>
</body>
</html>
"""


class JsonLdTests(unittest.TestCase):
    def test_max_date_modified_ignores_other_scripts(self) -> None:
        html = """
        <script>{"dateModified":"2030-01-01"}</script>
        <script type="application/ld+json">
          {"@type":"Article","dateModified":"2026-02-02T10:00:00Z"}
        </script>
        <script type="application/ld+json">
          {"@graph":[{"dateModified":"2026-06-06"},{"datePublished":"2026-12-12"}]}
        </script>
        """
        self.assertEqual(audit.jsonld_date_modified(html), date(2026, 6, 6))

    def test_regex_fallback_for_invalid_json(self) -> None:
        html = '<script type="application/ld+json">{not json "dateModified": "2026-07-07"}</script>'
        self.assertEqual(audit.jsonld_date_modified(html), date(2026, 7, 7))

    def test_maps_directory_url_to_index(self) -> None:
        root = Path("/site")
        self.assertEqual(
            audit.source_for_loc(root, "https://www.artiou.com/en/x/"),
            (root / "en/x/index.html").resolve(),
        )
        self.assertEqual(
            audit.source_for_loc(root, "https://www.artiou.com/en/"),
            (root / "en/index.html").resolve(),
        )
        self.assertIsNone(audit.source_for_loc(root, "https://example.com/en/x/"))

    def test_visible_text_drops_chrome_and_unescapes(self) -> None:
        html = PAGE % ("2026-01-01", "Caf&eacute;  &amp;  tea")
        self.assertEqual(audit.visible_text(html), "Paris museums Café & tea")


class GitDateTests(unittest.TestCase):
    def test_skips_whitespace_only_commits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            page = repo / "site" / "en" / "x" / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text("<p>hello</p>\n", encoding="utf-8")
            init_repo(repo)
            git(repo, "add", "site/en/x/index.html")
            git(repo, "commit", "-q", "-m", "add", when="2026-03-01T12:00:00+00:00")
            page.write_text("<p>hello world</p>\n", encoding="utf-8")
            git(repo, "add", "site/en/x/index.html")
            git(repo, "commit", "-q", "-m", "words", when="2026-04-02T12:00:00+00:00")
            page.write_text("<p>hello world</p> \n\n", encoding="utf-8")
            git(repo, "add", "site/en/x/index.html")
            git(repo, "commit", "-q", "-m", "whitespace", when="2026-05-09T12:00:00+00:00")
            found = audit.substantive_git_date(repo, "site/en/x/index.html")
            self.assertIsNotNone(found)
            self.assertEqual(found.day, date(2026, 4, 2))

    def test_skips_xdefault_and_analytics_only_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            page = repo / "site" / "en" / "guide" / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text(PAGE % ("2026-01-01", "Walk the left bank."), encoding="utf-8")
            init_repo(repo)
            git(repo, "add", "site/en/guide/index.html")
            git(repo, "commit", "-q", "-m", "content", when="2026-04-04T12:00:00+00:00")
            revised = PAGE % ("2026-01-01", "Walk the left bank.")
            revised = revised.replace("https://www.artiou.com/zh/", "https://www.artiou.com/en/")
            revised = revised.replace('<script src="app.js"></script>', '<script src="static-site.js" defer></script>')
            revised = revised.replace(
                '<script>document.querySelectorAll("[data-umami-event]").forEach(function (node) { node.addEventListener("click", function () {}); });</script>\n  ',
                "",
            )
            self.assertNotEqual(revised, PAGE % ("2026-01-01", "Walk the left bank."))
            self.assertEqual(audit.visible_text(revised), audit.visible_text(PAGE % ("2026-01-01", "Walk the left bank.")))
            page.write_text(revised, encoding="utf-8")
            git(repo, "add", "site/en/guide/index.html")
            git(repo, "commit", "-q", "-m", "chrome", when="2026-06-11T12:00:00+00:00")
            found = audit.substantive_git_date(repo, "site/en/guide/index.html")
            self.assertEqual(found.day, date(2026, 4, 4))
            self.assertEqual(found.sha, rev_parse(repo, "HEAD~1"))
            self.assertNotEqual(found.sha, rev_parse(repo, "HEAD"))

    def test_shallow_clone_exits_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            origin = Path(tmp) / "origin"
            clone = Path(tmp) / "clone"
            page = origin / "site" / "en" / "guide" / "index.html"
            page.parent.mkdir(parents=True)
            page.write_text(PAGE % ("2026-01-01", "First body."), encoding="utf-8")
            sitemap = origin / "site" / "sitemap.xml"
            sitemap.write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.artiou.com/en/guide/</loc><lastmod>2026-01-01</lastmod></url>
</urlset>
""",
                encoding="utf-8",
            )
            init_repo(origin)
            git(origin, "add", ".")
            git(origin, "commit", "-q", "-m", "one", when="2026-03-01T12:00:00+00:00")
            page.write_text(PAGE % ("2026-01-01", "Second body."), encoding="utf-8")
            git(origin, "add", ".")
            git(origin, "commit", "-q", "-m", "two", when="2026-04-01T12:00:00+00:00")
            subprocess.run(
                ["git", "clone", "-q", "--depth", "1", f"file://{origin}", str(clone)],
                check=True,
                capture_output=True,
                text=True,
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--site-root",
                    str(clone / "site"),
                    "--sitemap",
                    str(clone / "site" / "sitemap.xml"),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertIn("shallow clone: full git history required", proc.stderr)


class AuditTests(unittest.TestCase):
    def _write_page(self, repo: Path, html: str, when: str) -> Path:
        page = repo / "site" / "en" / "guide" / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(html, encoding="utf-8")
        init_repo(repo)
        git(repo, "add", "site/en/guide/index.html")
        git(repo, "commit", "-q", "-m", "add", when=when)
        return page

    def test_stale_future_missing_and_ok(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write_page(
                repo,
                '<script type="application/ld+json">{"dateModified":"2026-08-01"}</script>\n<p>Guide body</p>\n',
                "2026-04-02T12:00:00+00:00",
            )
            sitemap = repo / "site" / "sitemap.xml"
            sitemap.write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.artiou.com/en/guide/</loc><lastmod>2026-01-01</lastmod></url>
  <url><loc>https://www.artiou.com/en/guide/</loc><lastmod>2026-08-01</lastmod></url>
  <url><loc>https://www.artiou.com/en/missing/</loc><lastmod>2026-01-01</lastmod></url>
  <url><loc>https://www.artiou.com/en/guide/</loc><lastmod>2099-01-01</lastmod></url>
</urlset>
""",
                encoding="utf-8",
            )
            report = audit.audit(sitemap, repo / "site", repo, today=date(2026, 12, 9))
            statuses = [row["status"] for row in report["entries"]]
            self.assertEqual(statuses, ["STALE", "OK", "MISSING", "FUTURE"])
            self.assertEqual(report["entries"][0]["expected"], "2026-08-01")
            self.assertEqual(report["entries"][0]["basis"], "jsonld")
            self.assertEqual(report["entries"][0]["git"], "2026-04-02")
            self.assertEqual(report["entries"][0]["jsonld"], "2026-08-01")
            self.assertEqual(audit.exit_code(report), 1)

            ok_only = dict(report)
            ok_only["entries"] = [report["entries"][1]]
            ok_only["summary"] = {"urls": 1, "ok": 1, "stale": 0, "future": 0, "missing": 0}
            self.assertEqual(audit.exit_code(ok_only), 0)

    def test_cli_json_exits_nonzero_when_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write_page(
                repo,
                '<script type="application/ld+json">{"dateModified":"2026-03-03"}</script>\n<p>Visible body</p>\n',
                "2026-06-06T12:00:00+00:00",
            )
            sitemap = repo / "site" / "sitemap.xml"
            sitemap.write_text(
                """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://www.artiou.com/en/guide/</loc><lastmod>2026-01-01</lastmod></url>
</urlset>
""",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--json",
                    "--site-root",
                    str(repo / "site"),
                    "--sitemap",
                    str(sitemap),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["entries"][0]["status"], "STALE")
            self.assertEqual(payload["entries"][0]["expected"], "2026-06-06")
            self.assertEqual(payload["entries"][0]["basis"], "visible-content")
            self.assertIn("stale=1", audit.render_table(payload).splitlines()[-1])

    def test_warning_when_one_commit_covers_five_urls(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            init_repo(repo)
            urls = []
            for index in range(5):
                page = repo / "site" / "en" / f"p{index}" / "index.html"
                page.parent.mkdir(parents=True)
                page.write_text(f"<p>Page {index}</p>\n", encoding="utf-8")
                urls.append(f"https://www.artiou.com/en/p{index}/")
            blocks = "\n".join(
                f"  <url><loc>{loc}</loc><lastmod>2026-01-01</lastmod></url>" for loc in urls
            )
            sitemap = repo / "site" / "sitemap.xml"
            sitemap.write_text(
                "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n"
                "<urlset xmlns=\"http://www.sitemaps.org/schemas/sitemap/0.9\">\n"
                f"{blocks}\n</urlset>\n",
                encoding="utf-8",
            )
            git(repo, "add", ".")
            git(repo, "commit", "-q", "-m", "batch", when="2026-05-17T12:00:00+00:00")
            report = audit.audit(sitemap, repo / "site", repo, today=date(2026, 12, 9))
            self.assertEqual(len(report["warnings"]), 1)
            self.assertIn("determines the expected date for 5 URLs", report["warnings"][0])
            self.assertTrue(report["warnings"][0].startswith("WARNING: commit "))
            rendered = audit.render_table(report)
            self.assertIn(report["warnings"][0], rendered)


class RealSitemapTests(unittest.TestCase):
    def test_watched_pages_match_visible_content_date(self) -> None:
        sitemap = SITE / "sitemap.xml"
        report = audit.audit(sitemap, SITE, REPO, today=date.today())
        by_loc = {row["loc"]: row for row in report["entries"]}
        watched = []
        for loc, row in by_loc.items():
            path = urlparse(loc).path
            if path in {"/en/", "/zh/", "/fr/"} or any(f"/{slug}/" in path for slug in CONTENT_SLUGS):
                watched.append(row)
        found_hubs = {row["loc"] for row in watched}
        for hub in HUBS:
            self.assertIn(hub, found_hubs)
        for slug in ("mona-lisa-guide", "winged-victory-samothrace-guide", "venus-de-milo-guide", "monet-water-lilies-guide"):
            self.assertTrue(any(slug in row["loc"] for row in watched), slug)
        self.assertGreaterEqual(len(watched), 15)
        for row in watched:
            self.assertEqual(row["lastmod"], row["expected"], row["loc"])
            if row["lastmod"] == "2026-06-11":
                self.assertEqual(row["basis"], "visible-content", row["loc"])
            else:
                self.assertNotEqual(row["lastmod"], "2026-06-11", row["loc"])


if __name__ == "__main__":
    unittest.main()
