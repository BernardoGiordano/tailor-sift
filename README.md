# tailor-sift

[![skills.sh](https://skills.sh/b/BernardoGiordano/tailor-sift)](https://skills.sh/BernardoGiordano/tailor-sift)
[![Check](https://github.com/BernardoGiordano/tailor-sift/actions/workflows/check.yml/badge.svg)](https://github.com/BernardoGiordano/tailor-sift/actions/workflows/check.yml)

*Sift your commit history. Tailor every CV. (Tailor's Version.)*

An agent skill for Claude Code, Codex and other [Agent Skills](https://agentskills.io) compatible agents. Point it at your version-controlled folders (git, svn, mercurial) and it maps your real software engineering skills into an evidence-backed catalog:

- every skill gets a **0-100 score**, an **A/B/C level**, a **confidence**, the period you used it, role tracks and **evidence** (file paths, commit SHAs, PR links)
- flagship **projects** with CV-ready highlights, **quotable metrics** with sources, and a **gap analysis** against your current CV
- output is `skills.json`, with a stable [JSON Schema](skills/tailor-sift/references/skills.schema.json), plus a readable `SKILLS.md`, so other tools (tailored-CV generators, job matchers) can use it directly

## What you get

An excerpt of [examples/SKILLS.md](examples/SKILLS.md), rendered from the fictional [example catalog](skills/tailor-sift/assets/example-skills.json):

| Skill | Score | Lvl | Conf | Period | Evidence | Src | CV |
|---|---|---|---|---|---|---|---|
| Java (8 to 21) | 89 | A | H 0.90 | 2019-now | all billing services; Java 21 records and virtual threads in the 2025 services | W | Y |
| Go | 85 | A | H 0.95 | 2021-2026 | authored the queue engine, lease handling and retry scheduler (tinyqueue) | O | ~ |
| Apache Kafka | 64 | B | H 0.90 | 2024-now | payment event topics, outbox publisher and consumer retries | W | N |
| React (18 to 19) ‡ | 48 | C | M 0.54 | 2025-2026 | dashboard and forms of a personal budgeting app | P | N |
| AWS | 39 | C | L 0.20 | 2022-2023 | user reports running the billing staging environment on ECS; no repository evidence | | Y |

> **Claims to verify or reword**: "5+ years of AWS". No infrastructure code in any repository; only self-reported use in 2022-2023.

‡ marks work built with heavy AI-agent assistance. Src: W work, O public open source, P private personal.

## Install

Pick one route per agent. A plugin updates when a new version is released. skills.sh copies files you own and update by hand. Installing both gives you the skill twice.

<details>
<summary><strong>Claude Code</strong></summary>

```bash
claude plugin install tailor-sift --marketplace BernardoGiordano/tailor-sift
```

Inside a session, `/plugin install tailor-sift --marketplace BernardoGiordano/tailor-sift` does the same (Claude Code 2.1.275 or later). To update:

```bash
claude plugin marketplace update tailor-sift
claude plugin update tailor-sift
```

</details>

<details>
<summary><strong>Codex</strong></summary>

```bash
codex plugin marketplace add BernardoGiordano/tailor-sift
codex plugin add tailor-sift@tailor-sift
```

Codex refreshes the marketplace at startup.

</details>

<details>
<summary><strong>GitHub Copilot</strong> (CLI and VS Code)</summary>

```bash
copilot plugin marketplace add BernardoGiordano/tailor-sift
copilot plugin install tailor-sift@tailor-sift
```

In VS Code, run **Chat: Install Plugin From Source** and enter `https://github.com/BernardoGiordano/tailor-sift`.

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

Requirements: Python 3.9+ (standard library only) and the `git`, `svn` or `hg` command-line tools for the repositories you scan.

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

The catalog can contain employer internals and client names. Keep the output folder out of public repositories. The scripts only read repositories, strip credentials from remote URLs and never send repository content anywhere. Confidential projects carry a `public_name` that the `query` and `export` commands use automatically.

## Develop

```bash
python3 -m unittest discover -s tests -v   # unit tests, also run in CI
claude plugin validate . --strict          # plugin and marketplace manifests
claude plugin eval . --tag trigger         # does the skill fire when it should? (billed)
```

[AGENTS.md](AGENTS.md) has the repo rules and the release steps, and [evals/README.md](evals/README.md) covers the eval suites. Report bugs with the [bug template](https://github.com/BernardoGiordano/tailor-sift/issues/new?template=bug.yml).

## License

[MIT](LICENSE)
