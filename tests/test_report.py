"""Keep the portable report and the two GitHub entry points in sync."""

import base64
import json
import re
import unittest
from datetime import date
from pathlib import Path

from askmirror.classifier import LABELS
from askmirror.cli import example_rows, render_report
from askmirror.records import summarize


class ReportAssets(unittest.TestCase):
    def test_html_carries_fonts_and_licenses_without_network_requests(self):
        html = render_report([], False, "zh")
        self.assertNotIn("__ASKMIRROR_DATA__", html)
        self.assertNotIn("__FONT_", html)
        self.assertIn("font-src data:", html)
        self.assertIn("SIL OPEN FONT LICENSE", html)
        fonts = re.findall(r"url\(data:font/woff2;base64,([\w+/=]+)\)", html)
        self.assertEqual(len(fonts), 2)
        for content in fonts:
            self.assertTrue(base64.b64decode(content, validate=True).startswith(b"wOF2"))
        self.assertNotRegex(html, r"<(?:script|link|img)[^>]*\s(?:src|href)=")

    def test_report_has_the_same_categories_as_the_journal(self):
        html = render_report([], False, "zh")
        categories = json.loads(html.split("const kinds = ", 1)[1].split(";", 1)[0])
        self.assertEqual(tuple(categories), LABELS)
        self.assertIn("进度确认", html)
        self.assertIn("Check-ins", html)
        self.assertNotIn("待复核", html)
        self.assertNotIn("--review", html)

    def test_message_text_is_serialized_as_data(self):
        message = "</script><img src=x onerror=alert(1)>\n测试"
        html = render_report(
            [], False, "zh", messages=[[1, "2027-01-01T12:00:00+08:00", "codex", "task", message]]
        )
        self.assertNotIn(message, html)
        payload = json.loads(html.split("const data = ", 1)[1].split(";", 1)[0])
        self.assertEqual(payload["messages"][0][-1], message)

    def test_documentation_sample_matches_first_week_view(self):
        rows = example_rows(date(2027, 1, 1))
        summary = summarize([row for row in rows if row[0] >= "2026-12-26"])
        self.assertEqual(summary["total"], 146)
        self.assertEqual(summary["question"], 61)
        self.assertEqual(summary["correction"], 18)
        self.assertEqual(summary["task"], 60)
        self.assertEqual(summary["status"], 2)
        self.assertEqual(summary["classified"], 139)
        for lang in ("zh", "en"):
            page = render_report(rows, True, lang)
            payload = json.loads(page.split("const data = ", 1)[1].split(";", 1)[0])
            self.assertEqual(payload["lang"], lang)
            self.assertEqual(payload["rows"], rows)
            self.assertTrue(payload["demo"])

    def test_links_from_readmes_and_handbooks(self):
        repo = Path(__file__).resolve().parents[1]
        for name in ("README.md", "docs/README.en.md", "docs/guide.md", "docs/guide.en.md"):
            path = repo / name
            markdown = path.read_text(encoding="utf-8")
            links = re.findall(r'(?:\]\(|(?:href|src)=")([^")]+)', markdown)
            for url in links:
                if not url.startswith(("https://", "http://", "#")):
                    with self.subTest(doc=name, link=url):
                        self.assertTrue((path.parent / url.split("#", 1)[0]).is_file())
