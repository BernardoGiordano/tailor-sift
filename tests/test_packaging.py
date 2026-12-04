"""Skill frontmatter, plugin manifests, release version and repo prose rules."""
import json
import re
import unittest
from pathlib import Path

from helpers import ROOT

SKILLS_DIR = ROOT / "skills"
PLUGIN = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"
CHANGELOG = ROOT / "CHANGELOG.md"

# Agent Skills spec fields. claude.ai uploads and the Skills API reject any other key.
SPEC_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
YAML_INDICATORS = tuple("-?:,[]{}#&*!|>%@`")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
TEXT_SUFFIXES = {".md", ".py", ".json", ".yml", ".yaml", ".sh", ".txt"}
SKIP_DIRS = {".git", "__pycache__", "results", "node_modules"}
EM_DASH = chr(0x2014)


def skill_dirs():
    return sorted(p.parent for p in SKILLS_DIR.glob("*/SKILL.md"))


def frontmatter(path):
    """Top-level keys of a SKILL.md frontmatter block, with their raw values."""
    text = path.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise AssertionError(f"{path}: no frontmatter block")
    fields = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "\t")):
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise AssertionError(f"{path}: line without a key: {line!r}")
        fields[key.strip()] = value.strip()
    return fields


class SkillFrontmatterTest(unittest.TestCase):

    def test_there_is_at_least_one_skill(self):
        self.assertTrue(skill_dirs())

    def test_frontmatter_follows_the_spec(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                fields = frontmatter(folder / "SKILL.md")
                self.assertLessEqual(set(fields), SPEC_FIELDS, "non-spec frontmatter keys")
                name = fields.get("name", "")
                self.assertRegex(name, NAME_RE)
                self.assertLessEqual(len(name), 64)
                self.assertEqual(name, folder.name, "name must match the folder")
                self.assertTrue(1 <= len(fields.get("description", "")) <= 1024)
                self.assertLessEqual(len(fields.get("compatibility", "")), 500)

    def test_values_parse_as_plain_yaml(self):
        for folder in skill_dirs():
            for key, value in frontmatter(folder / "SKILL.md").items():
                if not value or value[0] in "'\"":
                    continue
                with self.subTest(skill=folder.name, key=key):
                    self.assertFalse(value.startswith(YAML_INDICATORS), "quote values that start with a YAML indicator")
                    self.assertNotIn(": ", value, "quote values that contain ': '")
                    self.assertNotIn(" #", value, "quote values that contain ' #'")

    def test_codex_metadata(self):
        for folder in skill_dirs():
            with self.subTest(skill=folder.name):
                text = (folder / "agents" / "openai.yaml").read_text(encoding="utf-8")
                self.assertRegex(text, r"(?m)^  display_name: \S")
                self.assertRegex(text, r"(?m)^  short_description: \S")


class ManifestTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.plugin = json.loads(PLUGIN.read_text(encoding="utf-8"))
        cls.market = json.loads(MARKETPLACE.read_text(encoding="utf-8"))

    def test_marketplace_lists_this_plugin(self):
        entry, = self.market["plugins"]
        self.assertEqual(entry["name"], self.plugin["name"])
        self.assertEqual(entry["source"], "./")

    def test_plugin_ships_every_skill(self):
        listed = {(ROOT / p).resolve() for p in self.plugin["skills"]}
        self.assertEqual(listed, {d.resolve() for d in skill_dirs()})

    def test_version_matches_changelog(self):
        version = self.plugin["version"]
        self.assertRegex(version, SEMVER_RE)
        top = re.search(r"(?m)^## (\d+\.\d+\.\d+)\b", CHANGELOG.read_text(encoding="utf-8"))
        self.assertIsNotNone(top, "CHANGELOG.md needs a '## x.y.z' entry")
        self.assertEqual(top.group(1), version, "bump plugin.json and CHANGELOG.md together")


class ProseTest(unittest.TestCase):

    def test_no_em_dashes(self):
        offenders = []
        for path in ROOT.rglob("*"):
            if path.suffix not in TEXT_SUFFIXES or SKIP_DIRS & set(path.relative_to(ROOT).parts):
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if EM_DASH in line:
                    offenders.append(f"{path.relative_to(ROOT)}:{number}")
        self.assertEqual(offenders, [], "rewrite these sentences without an em-dash")


if __name__ == "__main__":
    unittest.main()
