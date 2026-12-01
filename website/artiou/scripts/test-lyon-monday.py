#!/usr/bin/env python3
"""Offline content regressions for the English Lyon Monday guide (no network).

Run: python3 -B scripts/test-lyon-monday.py [--page path/to/index.html] -v
Official normal-week rules were checked on 2026-12-01; this does not test live hours
or rendered viewport positions. Recheck official sources before changing the rules.
"""

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest
from urllib.parse import unquote, urlsplit


SITE = Path(__file__).resolve().parents[1]
PAGE = SITE / "en/lyon-museum-guide/index.html"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}


class Element:
    def __init__(self, tag, attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def find(self, tag=None, **attrs):
        found = []
        for child in self.children:
            if not isinstance(child, Element):
                continue
            if (tag is None or child.tag == tag) and all(
                value in child.attrs.get(key, "").split() if key == "class"
                else child.attrs.get(key) == value for key, value in attrs.items()
            ):
                found.append(child)
            found.extend(child.find(tag, **attrs))
        return found

    def text(self):
        return " ".join(" ".join(child.text() if isinstance(child, Element) else child
                                 for child in self.children).split())


class PageParser(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.root = Element("document")
        self.stack = [self.root]
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag not in VOID:
            assert self.stack[-1].tag == tag, f"Mismatched HTML end tag: {tag}"
            self.stack.pop()

    def handle_data(self, data):
        self.stack[-1].children.append(data)


class LyonMondayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = PAGE.read_text(encoding="utf-8")
        parser = PageParser(cls.source)
        assert len(parser.stack) == 1, "Unclosed HTML element"
        cls.doc = parser.root
        cls.graph = []
        for script in cls.doc.find("script", type="application/ld+json"):
            data = json.loads(script.text())
            cls.graph.extend(data.get("@graph", [data]))

    def one(self, tag=None, **attrs):
        nodes = self.doc.find(tag, **attrs)
        self.assertEqual(len(nodes), 1, (tag, attrs))
        return nodes[0]

    def test_hero_answers_monday_and_gives_route_before_cta(self):
        hero = self.one("section", **{"class": "guide-hero"})
        copy = hero.find("div", **{"class": "guide-copy"})[0]
        leads = copy.find("p", **{"class": "hero-lead"})
        self.assertGreaterEqual(len(leads), 2)
        answer, route = leads[0].text(), leads[1].text()
        self.assertRegex(answer, r"Yes.*Beaux-Arts")
        self.assertIn("Wednesday to Monday", answer)
        self.assertIn("Tuesdays and bank holidays", answer)
        self.assertRegex(answer, r"Confluences.*Tuesday to Sunday.*Monday.*exception")
        self.assertRegex(route, r"One-day Monday route:.*Beaux-Arts.*2–3 hours.*lunch.*Terreaux.*Old Lyon")
        self.assertIn("fallback", route)
        self.assertLessEqual(len((answer + " " + route).split()), 120)
        self.assertLess(copy.text().index(route), copy.text().index("Start with the shortlist"))

    def test_metadata_and_article_match_the_correct_monday_choice(self):
        title = self.one("title").text()
        h1 = self.one("h1").text()
        for value in (title, h1):
            for term in ("lyon", "open on monday", "best", "one-day route"):
                self.assertIn(term, value.lower())
        for key in ("og:title", "twitter:title"):
            attr = "property" if key.startswith("og:") else "name"
            self.assertEqual(self.one("meta", **{attr: key}).attrs["content"], title)
        description = self.one("meta", name="description").attrs["content"]
        self.assertRegex(description, r"Monday: start with Beaux-Arts.*bank holidays")
        self.assertRegex(description, r"Confluences.*Monday exceptions")
        for key in ("og:description", "twitter:description"):
            attr = "property" if key.startswith("og:") else "name"
            self.assertEqual(self.one("meta", **{attr: key}).attrs["content"], description)
        article, = [item for item in self.graph if item["@type"] == "Article"]
        self.assertEqual(article["headline"], h1)
        self.assertEqual(article["description"], description)
        self.assertEqual(self.one("link", rel="canonical").attrs["href"],
                         "https://www.artiou.com/en/lyon-museum-guide/")

    def test_no_beaux_arts_normal_monday_closure_in_any_answer(self):
        # Catches the rejected list "Beaux-Arts, Lugdunum, ... normally closed Monday"
        # in visible text AND JSON-LD, even if the FAQ copies still agree.
        for node in self.doc.find("p") + self.doc.find("li"):
            self.assertNotRegex(node.text(), r"Beaux-Arts[^.!?;]*normally closed(?: on)? Monday")
        for section_id in ("quick-monday-answer", "monday-planner"):
            text = self.one("section", id=section_id).text()
            self.assertRegex(text, r"Beaux-Arts.*(?:regular Monday|open Monday)")
            self.assertIn("bank holidays", text)
        snapshot = self.one("aside", **{"class": "guide-sidecard"}).text()
        self.assertIn("Wednesday to Monday", snapshot)
        self.assertIn("Tuesday and bank holidays", snapshot)
        art_card = self.doc.find("article", **{"class": "museum-card"})[0].text()
        self.assertIn("Wednesday to Monday", art_card)
        self.assertIn("Tuesday and bank holidays", art_card)
        for item in self.graph:
            self.assertNotRegex(json.dumps(item, ensure_ascii=False),
                                r"Beaux-Arts[^.!?;]*normally closed(?: on)? Monday")

    def test_confluences_regular_rule_and_limited_monday_exceptions(self):
        faq = self.one("div", **{"class": "faq-list"})
        monday = next(item.text() for item in faq.find("details")
                      if "open on Monday" in item.find("summary")[0].text())
        card = self.doc.find("article", **{"class": "museum-card"})[1].text()
        quick = self.one("section", id="quick-monday-answer").text()
        for text in (monday, card, quick):
            self.assertIn("Tuesday to Sunday", text)
            for term in ("Zone A", "excluding summer", "Easter Monday", "Whit Monday"):
                self.assertIn(term, text)
            self.assertIn("official calendar", text)
        self.assertIn("December 1, 2026", self.one("aside", **{"class": "guide-sidecard"}).text())

    def test_all_seven_visible_faqs_exactly_match_json_ld(self):
        faq, = [item for item in self.graph if item["@type"] == "FAQPage"]
        visible = self.one("div", **{"class": "faq-list"}).find("details")
        self.assertEqual(len(visible), 7)
        self.assertEqual(len(faq["mainEntity"]), 7)
        for html, schema in zip(visible, faq["mainEntity"]):
            self.assertEqual(schema["@type"], "Question")
            self.assertEqual(schema["acceptedAnswer"]["@type"], "Answer")
            self.assertEqual(html.find("summary")[0].text(), schema["name"])
            self.assertEqual(html.find("p")[0].text(), schema["acceptedAnswer"]["text"])

    def test_route_does_not_send_monday_visitors_into_gadagne(self):
        routes = self.doc.find("article", **{"class": "route-card"})
        self.assertIn("On Monday, choose the walk rather than Gadagne", routes[0].text())
        self.assertIn("Wednesday to Sunday, not Monday", routes[1].text())
        self.assertIn("Monday opening confirmed by the official calendar", routes[2].text())
        faq = self.one("div", **{"class": "faq-list"})
        route = next(item.text() for item in faq.find("details")
                     if "easiest one-day" in item.find("summary")[0].text())
        self.assertRegex(route, r"normal Monday.*Beaux-Arts.*Terreaux.*Old Lyon")
        self.assertIn("bank holidays", route)
        self.assertIn("Wednesday to Sunday", route)

    def test_internal_links_and_fragments_resolve_in_static_source(self):
        id_list = [node.attrs["id"] for node in self.doc.find() if "id" in node.attrs]
        ids = set(id_list)
        self.assertEqual(len(ids), len(id_list), "Duplicate fragment ID")
        for link in self.doc.find("a"):
            href = link.attrs.get("href", "")
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc:
                continue
            if not parsed.path:
                if parsed.fragment:
                    self.assertIn(parsed.fragment, ids, href)
                continue
            path = SITE / parsed.path.lstrip("/") if parsed.path.startswith("/") else SITE / "en/lyon-museum-guide" / unquote(parsed.path)
            if path.is_dir():
                path /= "index.html"
            self.assertTrue(path.is_file(), href)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__, add_help=False)
    args.add_argument("--page", type=Path, default=PAGE)
    options, remaining = args.parse_known_args()
    PAGE = options.page.resolve()
    unittest.main(argv=[sys.argv[0], *remaining])
