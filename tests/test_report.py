"""Verify the standalone page against the generated results."""

import json
import re
import unittest

from src.publish import ROOT, matched_table, rows


class Publication(unittest.TestCase):
    def test_reordered_strategy_rows(self):
        items = rows("same_start_0900")
        expected = matched_table(items)
        self.assertEqual(expected, matched_table(items[::-1]))
        self.assertIn(["08:37", "20 / 20", "19 / 20"], expected)
        with self.assertRaises(ValueError):
            matched_table(items + items[:1])

    def test_incomplete_equal_start(self):
        item = {"strategy": "via45", "on_time": "3", "known": "4", "platform": "07:50"}
        self.assertEqual(matched_table([item]), [["07:50", "—", "3 / 4"]])
        item["known"] = "0"
        self.assertEqual(matched_table([item])[0][-1], "—")

    def test_static_release(self):
        doc = (ROOT / "docs/index.html").read_text()
        self.assertTrue((ROOT / "docs/.nojekyll").exists())
        self.assertNotIn("__PAYLOAD__", doc)
        self.assertNotRegex(doc, r"<(?:script|link|img)\b[^>]+(?:src|href)=")
        self.assertNotRegex(doc, r"\{\{[a-z]+\.(?:html|svg|js|css)\}\}")
        for key in ("planner", "evidence", "commute", "study"):
            self.assertIn(f'href="#{key}"', doc)
            self.assertIn(f'id="{key}"', doc)

    def test_embedded_data(self):
        doc = (ROOT / "docs/index.html").read_text()
        x = json.loads(
            re.search(
                r'<script type="application/json" id="data">(.*?)</script>', doc, re.S
            )[1]
        )
        self.assertEqual(len(x["profiles"]), 768)
        for key in (
            "calendar",
            "walk_scores",
            "walk_policy",
            "model_scores",
            "extension_deadlines",
        ):
            self.assertEqual(x[key], rows(key))
        self.assertEqual(
            x["profiles"]["117S-127S-0-8"]["via45"]["pair"][:2], [5801, 5194]
        )
        self.assertEqual(len(x["calls"]), 140)
        self.assertEqual(len(x["matched"]), 26)
