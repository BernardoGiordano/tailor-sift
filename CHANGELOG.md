# Changelog

Each release bumps `version` in `.claude-plugin/plugin.json` to match the top entry here. Plugin installs update only when that field changes.

## 1.0.0 (2026-12-04)

First public release.

- `tailor-sift` skill with `sift.py`, `tailor.py`, the scoring rubric, the taxonomy and catalog schema 1.0.
- Claude Code plugin and marketplace manifests, which Codex and Copilot CLI also read.
- Unit tests, CI on Python 3.9 and the latest 3.x, and an eval suite for `claude plugin eval`.
