"""Exercise replacement uploads without Git, credentials or network access."""
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import release


class ReplacementTests(unittest.TestCase):
    def test_patch_only_after_both_verified_uploads(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            notes = root / "notes.md"
            notes.write_text("verified notes")
            files = ["wallhaven-gallery-0.9.0.zip", "wallhaven-gallery-0.9.0-portable.zip"]
            for name in files:
                (root / name).write_bytes(name.encode())
            remote = dict(id=1, upload_url="https://example.invalid/upload", assets=[])
            replies = [dict(name=name, state="uploaded", digest="sha256:" +
                            hashlib.sha256(name.encode()).hexdigest()) for name in files]
            with (patch.object(release, "DIST", root), patch.object(release, "SIGNED_NOTES", notes),
                  patch.object(release, "load_version", return_value="0.9.0"),
                  patch.object(release.subprocess, "run"), patch.object(release, "git_token"),
                  patch.object(release, "repo_slug", return_value="example/test"),
                  patch.object(release, "find_release", return_value=remote) as find,
                  patch.object(release, "ensure_tag") as tag, patch.object(release, "is_newest", return_value=True),
                  patch.object(release, "api") as api, patch("sys.argv", ["release.py"])):
                api.side_effect = [replies[0], dict(replies[1], digest="wrong")]
                with self.assertRaises(RuntimeError):
                    release.main()
                self.assertEqual([c.args[2] for c in api.call_args_list], ["POST", "POST"])
                api.reset_mock()
                api.side_effect = [*replies, remote, []]
                self.assertEqual(release.main(), 0)
                self.assertEqual([c.args[2] for c in api.call_args_list[:3]], ["POST", "POST", "PATCH"])
                self.assertEqual(find.call_args.args[0], "wallhaven-gallery-0.9.0")
                tag.assert_not_called()
