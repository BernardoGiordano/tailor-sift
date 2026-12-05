<h1 align="center">tailor-sift</h1>

<p align="center">
  <a href="https://skills.sh/BernardoGiordano/tailor-sift"><img src="https://skills.sh/b/BernardoGiordano/tailor-sift" alt="skills.sh"></a>
  <a href="https://github.com/BernardoGiordano/tailor-sift/actions/workflows/check.yml"><img src="https://github.com/BernardoGiordano/tailor-sift/actions/workflows/check.yml/badge.svg" alt="Check"></a>
</p>

<p align="center"><em>Sift your commit history. Tailor every CV.</em> <sub>(Tailor's Version.)</sub></p>

An agent skill for Claude Code, Codex and other [Agent Skills](https://agentskills.io) compatible agents. Point it at your version-controlled folders (git, svn, mercurial) and it maps your real software engineering skills into an evidence-backed catalog:

- every skill gets a **0-100 score**, an **A/B/C level**, a **confidence**, the period you used it, role tracks and **evidence** (file paths, commit SHAs, PR links)
- flagship **projects** with CV-ready highlights, **quotable metrics** with sources, and a **gap analysis** against your current CV
- output is `skills.json`, with a stable [JSON Schema](skills/tailor-sift/references/skills.schema.json), plus a readable `SKILLS.md`, so other tools (tailored-CV generators, job matchers) can use it directly

## Install

Pick one route per agent, because two routes load the skill twice. Each route says how it updates.

<details>
<summary><strong>Claude Code</strong></summary>

```bash
claude plugin install tailor-sift --marketplace BernardoGiordano/tailor-sift
```

This needs Claude Code 2.1.292 or later. Inside a session, `/plugin install tailor-sift --marketplace BernardoGiordano/tailor-sift` asks you to confirm the marketplace and pick a scope (2.1.275 or later). On older versions, run `claude plugin marketplace add BernardoGiordano/tailor-sift`, then `claude plugin install tailor-sift@tailor-sift`.

To update, run `claude plugin update tailor-sift`. To get new releases without asking, run `/plugin`, open the **Marketplaces** tab, select `tailor-sift` and turn on auto-update.

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add BernardoGiordano/tailor-sift
codex plugin add tailor-sift@tailor-sift
```

Codex refreshes the marketplace at startup. To refresh now, run `codex plugin marketplace upgrade tailor-sift`.

</details>

<details>
<summary><strong>GitHub Copilot</strong> (CLI and VS Code)</summary>

```bash
copilot plugin marketplace add BernardoGiordano/tailor-sift
copilot plugin install tailor-sift@tailor-sift
```

To update, run `copilot plugin update tailor-sift`.

In VS Code, run **Chat: Install Plugin from Source** and enter `https://github.com/BernardoGiordano/tailor-sift`. To update, run **Chat: Update Plugins**.

</details>

<details>
<summary><strong>Gemini CLI</strong> (manual updates)</summary>

```bash
gemini skills install https://github.com/BernardoGiordano/tailor-sift.git --path skills
```

Re-run the command to update.

</details>

<details>
<summary><strong>Any other agent, or editable files</strong> (manual updates)</summary>

Needs Node.js 22.20 or later.

```bash
npx skills@latest add BernardoGiordano/tailor-sift
```

Add `-g` to install for all projects and `-a <agent>` to skip the agent picker. To update, run `npx skills@latest update`.

</details>

<details>
<summary><strong>From a clone</strong> (development)</summary>

```bash
git clone https://github.com/BernardoGiordano/tailor-sift.git
ln -s "$PWD/tailor-sift/skills/tailor-sift" ~/.claude/skills/tailor-sift
ln -s "$PWD/tailor-sift/skills/tailor-sift" ~/.agents/skills/tailor-sift
```

`git pull` keeps the linked skill current.

</details>

Requirements: Python 3.9+ (standard library only) and the `git`, `svn` or `hg` command-line tools for the repositories you scan. The agent reads your repositories directly, so use one that runs on your computer, such as Claude Code, Codex, Copilot, Gemini CLI or Cowork. In claude.ai chat it can't reach your folders.

## Use it

Ask your agent in plain words, for example:

> /tailor-sift Map my coding skills from ~/workspace and ~/oss. I commit as ada@work.example, ada.rossi@gmail.com and svn user a.rossi.

> /tailor-sift Refresh my skills catalog with what I did since the last update.

> /tailor-sift Here's a job ad (job.txt). Which of my skills and projects should go on a tailored CV?

The agent runs the scripts, reads the code behind the numbers, rates each skill against the [scoring rubric](skills/tailor-sift/references/scoring.md) and writes:

```
<out>/
├── signals.json, signals.md   raw numbers from sift.py
├── evidence/<source>.md       reading notes per repository, with paths and SHAs
├── skills.json                the catalog
└── SKILLS.md                  the rendered catalog
```

## Use the catalog from other tools

The scripts also work without an agent. From a clone of this repository:

```bash
cd skills/tailor-sift
python3 scripts/sift.py --list-authors ~/workspace               # which identities are yours?
python3 scripts/sift.py -a you@example.com --out out ~/workspace  # numbers per repository
python3 scripts/tailor.py score out/skills.json                    # recompute scores after edits
python3 scripts/tailor.py render out/skills.json -o out/SKILLS.md
python3 scripts/tailor.py query out/skills.json --jd job.txt --top 25          # rank against a job ad
python3 scripts/tailor.py query out/skills.json --track BE --min-level B --format json
python3 scripts/tailor.py export out/skills.json --format jsonresume           # JSON Resume skills + projects
python3 scripts/tailor.py diff old/skills.json out/skills.json                 # what changed since last time
```

For a CV generator, the useful fields are `score`, `level`, `confidence`, `period`, `versions`, `aliases`, `tracks`, `visibility` (whether evidence can be cited), `ai_assistance` and `projects[].highlights`. The [example catalog](skills/tailor-sift/assets/example-skills.json) shows every field the agent writes, and [its scored copy](tests/fixtures/example-scored.json) adds the fields `tailor.py score` computes.

## How scores work

| | |
|---|---|
| Score | Weighted mix of depth (25%), sustain (20%), volume (15%), ownership (15%), impact (15%) and recency (10%). The agent rates the first five from 0 to 5 against anchored rubrics; the script computes recency and the score |
| Level | A 70+ (expert, sustained production use), B 50-69 (proficient, shipped), C below 50 (familiar, proof of concept or long ago) |
| Confidence | From how the work is tied to you (authored commits, merged upstream PRs, svn last-author, unversioned folders, self-reported) and how strong each piece of evidence is, minus a penalty for heavily AI-generated work |

Details and calibration examples: [scoring.md](skills/tailor-sift/references/scoring.md).

## Privacy

The catalog can contain employer internals and client names. Keep the output folder out of public repositories. Confidential projects carry a `public_name` that the `query` and `export` commands use automatically.

The plugin has no hooks or MCP servers, and it never sends repository content anywhere. Here is everything it runs or contacts:

- The Python scripts run read-only `git`, `svn` and `hg` commands on the folders you name. They write only to the output folder and the catalog file you point them at, and they strip credentials from remote URLs.
- For svn working copies, `svn log` reads history from the repository's server, with the credentials svn already has.
- Only if you give a GitHub handle and `gh` is logged in, the agent makes read-only GitHub API calls through `gh` for public stars, release downloads and merged pull requests. The calls are listed in [method.md](skills/tailor-sift/references/method.md) section 7.

## Develop

```bash
python3 -m unittest discover -s tests -v   # unit tests, also run in CI
claude plugin validate . --strict          # plugin and marketplace manifests
claude plugin eval . --tag trigger         # does the skill fire when it should? (billed)
```

[AGENTS.md](AGENTS.md) has the repo rules and the release steps, and [evals/README.md](evals/README.md) covers the eval suites. Report bugs with the [bug template](https://github.com/BernardoGiordano/tailor-sift/issues/new?template=bug.yml).

## License

[MIT](LICENSE)
