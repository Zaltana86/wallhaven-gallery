"""Online help must lead from each README to a usable illustrated guide."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class OnlineHelpTests(unittest.TestCase):
    def test_readmes_link_to_localized_guides_and_images(self):
        for suffix, lang in (("", "en"), (".zh-CN", "zh")):
            with self.subTest(lang=lang):
                readme = ROOT / f"README{suffix}.md"
                guide = ROOT / f"docs/guide{suffix}.md"
                self.assertIn(f"](docs/{guide.name})", readme.read_text(encoding="utf-8"))
                body = guide.read_text(encoding="utf-8")
                self.assertIn(f"](../{readme.name})", body)
                for page in ("downloads", "account"):
                    self.assertIn(f"](images/{page}-{lang}.png)", body)
                for source in (readme, guide):
                    for link in re.findall(r"\]\(([^)]+)\)", source.read_text(encoding="utf-8")):
                        path = link.partition("#")[0]
                        if path and not path.startswith("https://"):
                            self.assertTrue((source.parent / path).is_file(), link)
