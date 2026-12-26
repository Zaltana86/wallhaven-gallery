"""Verify the offline guides without launching a browser."""
from pathlib import Path
import re
import unittest

from tools import build_manual


class ManualTests(unittest.TestCase):
    def test_guides_are_self_contained_and_keep_all_instructions(self):
        docs = Path(__file__).resolve().parents[1] / "docs"
        for lang, name in (("en", "guide.md"), ("zh-CN", "guide.zh-CN.md")):
            with self.subTest(lang=lang):
                source = docs / name
                page, md = build_manual.render_guide(source, lang)
                lines = source.read_text(encoding="utf-8").splitlines()
                images = [line for line in lines if line.startswith("![")]
                self.assertGreaterEqual(len(images), 2)
                self.assertEqual(page.count('src="data:image/png;base64,'), len(images))
                self.assertNotIn("](images/", md)
                self.assertIn("v" + build_manual.VER, page)
                self.assertIn("v" + build_manual.VER, md)
                self.assertIn("About &amp; updates" if lang == "en" else "关于与更新", page)
                for line in lines:
                    if not line or line == "---" or line in images:
                        continue
                    self.assertIn(line, md)
                    text = re.sub(r"^(?:#{1,2}|\d+\.) ", "", line)
                    self.assertIn(build_manual.inline(text), page)
