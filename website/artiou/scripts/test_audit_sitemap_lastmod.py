#!/usr/bin/env python3
"""audit-sitemap-lastmod.py 的离线测试，不读取线上 sitemap。"""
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

SCRIPT = Path(__file__).with_name("audit-sitemap-lastmod.py")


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
            self.assertEqual(
                audit.substantive_git_date(repo, "site/en/x/index.html"),
                date(2026, 4, 2),
            )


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
                '<script type="application/ld+json">{"dateModified":"2026-08-01"}</script>\n',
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
            self.assertEqual(report["entries"][0]["git"], "2026-04-02")
            self.assertEqual(report["entries"][0]["jsonld"], "2026-08-01")
            self.assertEqual(audit.exit_code(report), 1)

            ok_only = audit.audit(sitemap, repo / "site", repo, today=date(2026, 12, 9))
            ok_only["entries"] = [ok_only["entries"][1]]
            ok_only["summary"] = {"urls": 1, "ok": 1, "stale": 0, "future": 0, "missing": 0}
            self.assertEqual(audit.exit_code(ok_only), 0)

    def test_cli_json_exits_nonzero_when_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write_page(
                repo,
                '<script type="application/ld+json">{"dateModified":"2026-03-03"}</script>\n',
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
            self.assertIn("stale=1", audit.render_table(payload).splitlines()[-1])


if __name__ == "__main__":
    unittest.main()
