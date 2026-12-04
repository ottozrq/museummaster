#!/usr/bin/env python3
"""Regression test for sitemap-core.xml URL count and required zh pages.

Ensures the core sitemap maintains 75 entries and includes the three
Chinese guide pages (Louvre, Orsay, Mona Lisa) that were previously missing.
"""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
EXPECTED_URL_COUNT = 75
REQUIRED_ZH_URLS = [
    "https://www.artiou.com/zh/louvre-first-time-visitor-guide/",
    "https://www.artiou.com/zh/musee-orsay-guide/",
    "https://www.artiou.com/zh/mona-lisa-guide/",
]


def test_sitemap_core() -> int:
    sitemap_path = Path(__file__).parent / "sitemap-core.xml"
    if not sitemap_path.exists():
        print(f"FAIL: sitemap-core.xml not found at {sitemap_path}")
        return 1

    tree = ET.parse(sitemap_path)
    locs = [node.text for node in tree.getroot().findall("sm:url/sm:loc", SITEMAP_NS) if node.text]

    errors: list[str] = []

    if len(locs) != EXPECTED_URL_COUNT:
        errors.append(f"URL count mismatch: expected {EXPECTED_URL_COUNT}, got {len(locs)}")

    missing = [url for url in REQUIRED_ZH_URLS if url not in locs]
    if missing:
        errors.append(f"Missing required zh URLs: {missing}")

    if errors:
        for err in errors:
            print(f"FAIL: {err}")
        return 1

    print(f"PASS: sitemap-core.xml has {len(locs)} URLs and includes all required zh pages")
    return 0


if __name__ == "__main__":
    sys.exit(test_sitemap_core())
