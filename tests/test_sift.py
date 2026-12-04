"""sift.py against a throwaway workspace, plus tailor.py init on its signals."""
import json
import tempfile
import unittest
from pathlib import Path

from helpers import GIT_ENV, git, make_workspace, run_script


class SiftTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.ws = make_workspace(base / "ws")
        cls.repo = cls.ws / "shop"
        cls.head_before = git(cls.repo, "rev-parse", "HEAD")
        cls.out = base / "out"
        run_script("sift", "-a", "ada@example.com", "--out", cls.out, cls.ws, env=GIT_ENV)
        cls.signals = json.loads((cls.out / "signals.json").read_text(encoding="utf-8"))
        cls.shop = cls.signals["repos"][0]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_finds_one_repository(self):
        self.assertEqual(len(self.signals["repos"]), 1)
        self.assertEqual(self.shop["id"], "shop")
        self.assertEqual(self.shop["vcs"], "git")

    def test_attributes_only_the_subjects_commits(self):
        self.assertEqual(self.shop["commits_total"], 4)
        self.assertEqual(self.shop["contributors"], 2)
        self.assertEqual(self.shop["subject"]["commits"], 3)
        self.assertEqual(self.signals["totals"]["subject_commits"], 3)

    def test_records_period_and_activity(self):
        subject = self.shop["subject"]
        self.assertEqual(subject["first"], "2024-01-10")
        self.assertEqual(subject["last"], "2025-02-11")
        self.assertEqual(subject["active_days"], 3)
        self.assertEqual(self.signals["totals"]["per_year"], {"2024": 2, "2025": 1})

    def test_counts_only_the_subjects_languages(self):
        languages = [lang["language"] for lang in self.shop["subject"]["languages"]]
        self.assertEqual(languages, ["Python", "TypeScript"])
        top = self.shop["subject"]["top_files"][0]
        self.assertEqual(top, {"path": "app/cart.py", "commits": 2})

    def test_reads_manifest_dependencies(self):
        manifest = self.shop["manifests"][0]
        self.assertEqual(manifest["type"], "npm")
        self.assertEqual(manifest["deps"], [{"name": "react", "version": "^18.2.0"}])
        self.assertEqual(manifest["touched_by_subject"], 1)

    def test_lists_unversioned_folders(self):
        unversioned = self.signals["unversioned"]
        self.assertEqual([u["id"] for u in unversioned], ["notes"])
        self.assertEqual(unversioned[0]["vcs"], "none")

    def test_leaves_the_repository_untouched(self):
        self.assertEqual(git(self.repo, "rev-parse", "HEAD"), self.head_before)
        self.assertEqual(git(self.repo, "status", "--porcelain", "--ignored"), "")

    def test_writes_a_summary(self):
        summary = (self.out / "signals.md").read_text(encoding="utf-8")
        self.assertIn("shop", summary)

    def test_list_authors_shows_every_identity(self):
        out = run_script("sift", "--list-authors", self.ws, env=GIT_ENV).stdout
        self.assertIn("Ada Rossi <ada@example.com>", out)
        self.assertIn("Bob Other <bob@example.com>", out)

    def test_init_builds_a_catalog_skeleton(self):
        catalog = self.out / "skills.json"
        run_script("tailor", "init", self.out / "signals.json", "--name", "Ada Rossi", "-o", catalog)
        data = json.loads(catalog.read_text(encoding="utf-8"))
        self.assertEqual(data["subject"]["name"], "Ada Rossi")
        self.assertEqual(sorted(s["id"] for s in data["sources"]), ["notes", "shop"])


if __name__ == "__main__":
    unittest.main()
