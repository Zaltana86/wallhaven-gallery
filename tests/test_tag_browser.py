"""Offline catalog and compatibility with previously saved exact tags."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "wallhaven"))
import tag_browser as tags
import wallpaper as W


class TagBrowserTest(unittest.TestCase):
    def test_category_mapping(self):
        children = [c for p in tags.CATALOG for c in p["children"]]
        ids = [c["id"] for c in children]
        self.assertEqual(len(ids), 47)
        self.assertTrue(all(c["name_zh"] and c["name"] and c["query"] for c in children))
        self.assertEqual(len(set(tags.category_queries(ids))), 47)
        self.assertEqual(tags.category_queries([32, 41]), ["movies", "landscape"])
        for bad in ([32, 32], [3], [None], [False], [32.0], ["32"], {}):
            with self.assertRaises(ValueError):
                tags.category_queries(bad)

    def test_category_groups(self):
        for source in ("wallhaven", "wallhaven-web"):
            cfg = W.Config(source=source, selected_categories=[32, 41], queries=["movies", "sky"])
            self.assertEqual(W.query_groups(cfg), ["movies", "landscape"])
            cfg.include_keywords = True
            self.assertEqual(W.query_groups(cfg), ["movies", "landscape", "sky"])
            cfg.selected_tags = [{"id": 32, "name": "legacy"}]
            self.assertEqual(W.query_groups(cfg), ["movies", "landscape", "id:32", "sky"])
            cfg.source = "safebooru"
            self.assertEqual(W.query_groups(cfg), ["movies", "sky"])

    def test_exact_groups_and_legacy_queries(self):
        selected = [{"id": 2729, "name": "sky"}, {"id": 15864, "name": "mountain pass"}]
        for source in ("wallhaven", "wallhaven-web"):
            cfg = W.Config(source=source, selected_tags=selected, query="sky", exclude="-rain")
            self.assertEqual(W.query_groups(cfg), ["id:2729", "id:15864"])
            self.assertEqual(W.effective_query(replace(cfg, query="id:2729")), "id:2729")
            self.assertEqual(W.effective_query(cfg), "sky -rain")
            cfg.include_keywords = True
            cfg.queries = [" ", "id:2729", " clouds ", "clouds"]
            self.assertEqual(W.query_groups(cfg), ["id:2729", "id:15864", "clouds"])
            cfg.queries = []
            cfg.query = ""
            self.assertEqual(W.query_groups(cfg), ["id:2729", "id:15864"])
            cfg.selected_tags = []
            self.assertEqual(W.query_groups(cfg), [""])
        other = W.Config(source="safebooru", query="sky", selected_tags=selected)
        self.assertEqual(W.query_groups(other), ["sky"])
