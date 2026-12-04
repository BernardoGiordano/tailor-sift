# Working on this repository

This repo ships one agent skill, `tailor-sift`, as a Claude Code plugin that Codex, Copilot CLI, Gemini CLI and skills.sh can also install.

## Layout

| Path | What it is |
|---|---|
| `skills/tailor-sift/` | The skill. Everything here is copied into users' agents, so keep repo tooling out of it |
| `.claude-plugin/plugin.json` | Plugin manifest: name, version, skill paths |
| `.claude-plugin/marketplace.json` | Makes the repo its own marketplace |
| `tests/` | Standard-library `unittest` suite, run in CI |
| `tests/fixtures/example-scored.json` | The example catalog after `tailor.py score`, the golden file for scoring |
| `examples/SKILLS.md` | The golden catalog rendered, the golden file for `render` and the README excerpt |
| `evals/` | `claude plugin eval` suites, run by hand. See `evals/README.md` |

## Rules

- Keep `SKILL.md` frontmatter to the Agent Skills spec fields: `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`. claude.ai uploads and the Skills API reject any other key.
- Keep `name` equal to the skill's folder name.
- Keep the scripts standard-library only and working on Python 3.9.
- The scripts only read repositories. Never add a code path that writes to one.
- The plugin name `tailor-sift` is permanent, because installs are keyed on it.
- The icon is the PNG in .claude-plugin. Anthropic's directory reads it once, at the first submission, so replacing it later changes nothing.
- Anthropic's directory holds a version for manual review when a non-image file passes 256 KiB, the repo passes 512 files, or a file names a bundled image inside backticks or a code block. Name images in plain text.
- When the skill gains a new way to run commands or reach the network, list it in the README's Privacy section. The directory's security scan fails behavior the README doesn't disclose.
- No em-dashes in any file. Rewrite the sentence instead.
- The example data is fictional. Never put real employer, client or personal data in the repo.

## Check a change

```bash
python3 -m unittest discover -s tests -v
claude plugin validate . --strict
```

After changing `SKILL.md`'s description or workflow, run the triggering evals: `claude plugin eval . --tag trigger`.

## Change scoring, the example or rendering

The golden files fail the tests on purpose when output changes. If the change is intended, regenerate them and review the diff:

```bash
cp skills/tailor-sift/assets/example-skills.json tests/fixtures/example-scored.json
python3 skills/tailor-sift/scripts/tailor.py score tests/fixtures/example-scored.json
python3 skills/tailor-sift/scripts/tailor.py render tests/fixtures/example-scored.json -o examples/SKILLS.md
```

`assets/example-skills.json` stays unscored and compactly formatted, because the agent reads it on every run.

## Release

1. Add an entry to the top of `CHANGELOG.md` and set the same version in `.claude-plugin/plugin.json`. Installed plugins update only when that version changes.
2. Commit, then tag with `claude plugin tag . --push`, which checks that both manifests agree and pushes `tailor-sift--v<version>`.
3. Anthropic's directory scans each push to `main`. Publish a version that passes from the developer portal at claude.ai/directory/manage.
