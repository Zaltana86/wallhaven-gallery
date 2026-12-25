"""Exercise the same configuration paths used by the local service and downloader."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "wallhaven"))
import wallpaper as W
import config_manager as C


class ConfigTests(unittest.TestCase):
    def test_login_does_not_mix_old_account_with_current_config(self):
        import wallhaven_login as login
        self.file.write_text('{"proxy":"http://localhost:9000"}', encoding="utf-8")
        (self.app / "config.json").write_text(
            '{"username":"old","password":"old","proxy":"http://localhost:9001"}', encoding="utf-8")
        cfg = login.Config()
        self.assertEqual(login.load_credentials(cfg), "")
        self.assertFalse(cfg.username or cfg.password)
        self.assertEqual(cfg.proxy_hint, "http://localhost:9000")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.root / "src" / "wallhaven"
        self.app.mkdir(parents=True)
        (self.root / "pyproject.toml").touch()
        mock = patch.object(W, "BASE_DIR", self.app)
        mock.start()
        self.addCleanup(mock.stop)
        self.file = self.root / "config.json"

    def test_source_and_packaged_paths(self):
        self.assertEqual(W.config_paths()[0], self.file)
        legacy = self.app.parent / "config.json"
        legacy.write_text('{"count": 12}', encoding="utf-8")
        self.assertEqual(C.read()["values"]["count"], 12)
        self.file.write_text('{"count": 15}', encoding="utf-8")
        self.assertEqual(C.read()["values"]["count"], 15)
        with patch.object(W, "BASE_DIR", self.root / "release" / "wallhaven"):
            self.assertEqual(W.config_paths()[0], self.root / "release" / "config.json")

    def test_first_save_and_isolated_task(self):
        first = C.read()
        self.assertFalse(self.file.exists())
        first["values"].update(queries=["sky", "snow"], out_root="pics")
        saved = C.save(**first)
        task = C.snapshot(**saved)
        C.save({"queries": ["rain"]}, saved["revision"])
        self.assertEqual(task.queries, ["sky", "snow"])
        self.assertEqual(task.index_out, self.root / "pics" / "wall.html")
        cli = W.Config()
        self.assertTrue(W.load_user_config(cli))
        self.assertEqual(cli.queries, ["rain"])
        self.assertEqual(task.out_root, cli.out_root)
        self.assertEqual(C.read()["values"]["out_root"], "pics")

    def test_form_only_snapshot_and_external_edit(self):
        baseline = '{"query":"old", "dedup":"false", "out_root":"pics", "top_range":null}'
        self.file.write_text(baseline, encoding="utf-8")
        saved = C.read()
        self.assertFalse(saved["values"]["dedup"])
        self.assertEqual(saved["values"]["top_range"], "")
        cfg = C.snapshot({"query": "new", "top_range": "year"}, saved["revision"])
        self.assertEqual(cfg.query, "new")
        self.assertEqual(cfg.top_range, "1y")
        self.assertEqual(self.file.read_text(), baseline)
        self.file.write_text('{"query": "outside"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            C.snapshot(**saved)
        with self.assertRaises(ValueError):
            C.save(**saved)
        self.assertEqual(C.read()["values"]["query"], "outside")

    def test_commented_example_and_new_values(self):
        example = Path(__file__).resolve().parents[1] / "config.example.json"
        self.file.write_bytes(example.read_bytes())
        saved = C.save({"count": 6, "dedup": False, "query": "city #2 // blue"},
                       C.read()["revision"])
        self.assertEqual(saved["values"]["count"], 6)
        self.assertEqual(saved["values"]["query"], "city #2 // blue")
        self.assertFalse(saved["values"]["dedup"])
        self.assertEqual(C.snapshot(**saved).out_root, self.root / "wallpaper")

    def test_preserve_comments_custom_fields_and_private_values(self):
        path = self.file.with_suffix(".jsonc")
        text = '''{
            # test
            "count": 7, // keep
            "top_range": "year",
            "password": "private",
            "username": "private",
            "proxy": "http://name:private@localhost:1080",
            "custom": {"count": 3, "url": "https://example.test/#q"},
            "index_root": "all",
            "queries": [/* keep */ "city"]
        }'''
        path.write_text(text, encoding="utf-8-sig")
        state = C.read()
        self.assertNotIn("private", json.dumps(state))
        self.assertEqual(state["values"]["top_range"], "1y")
        state["values"].update(count=11, out_root="pics")
        saved = C.save(**state)
        self.assertFalse(self.file.exists())
        self.assertNotIn("private", json.dumps(saved))
        written = path.read_text(encoding="utf-8-sig")
        for token in ("# test", "// keep", "/* keep */", '"count": 3', '"password": "private"'):
            self.assertIn(token, written)
        self.assertEqual(saved["values"]["count"], 11)
        task = C.snapshot(**saved)
        self.assertEqual(task.index_root, self.root / "all")
        self.assertEqual(task.proxy, "http://name:private@localhost:1080")

    def test_invalid_stale_and_interrupted_saves_never_overwrite(self):
        rev = C.read()["revision"]
        for change in ({"count": True}, {"count": 0}, {"sleep": float("nan")},
                       {"sleep": 0.1}, {"retries": 0}, {"purity": "000"},
                       {"categories": "10"}, {"queries": [None]}, {"atleast": "0x240"},
                       {"ratios": "7x9"}, {"sorting": "bad"}, {"out_root": ""},
                       {"proxy": "bad"}, {"password": "private"}, {"log_file": "new.log"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                C.save(change, rev)
        self.assertFalse(self.file.exists())
        self.file.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            C.save({"count": 3}, rev)
        with patch("config_manager.os.replace", side_effect=PermissionError):
            with self.assertRaises(ValueError):
                C.save({"count": 3}, C.read()["revision"])
        self.assertEqual(self.file.read_bytes(), b"{}")
        self.file.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            C.read()
