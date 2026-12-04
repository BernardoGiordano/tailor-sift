# tailor-sift

*Sift your commit history. Tailor every CV. (Tailor's Version.)*

An agent skill for Claude Code, Codex and other [Agent Skills](https://agentskills.io) compatible agents. Point it at your version-controlled folders (git, svn, mercurial) and it maps your real software engineering skills into an evidence-backed catalog:

- every skill gets a **0-100 score**, an **A/B/C level**, a **confidence**, the period you used it, role tracks and **evidence** (file paths, commit SHAs, PR links)
- flagship **projects** with CV-ready highlights, **quotable metrics** with sources, and a **gap analysis** against your current CV
- output is `skills.json`, with a stable [JSON Schema](references/skills.schema.json), plus a readable `SKILLS.md`, so other tools (tailored-CV generators, job matchers) can use it directly

## Install

The skill is the whole `tailor-sift/` folder. Copy or symlink it where your agent looks for skills:

| Agent | Personal (all projects) | One project |
|---|---|---|
| Claude Code | `~/.claude/skills/tailor-sift` | `.claude/skills/tailor-sift` |
| Codex | `~/.agents/skills/tailor-sift` (older versions: `~/.codex/skills/tailor-sift`) | `.agents/skills/tailor-sift` |

```bash
ln -s "$PWD/tailor-sift" ~/.claude/skills/tailor-sift
ln -s "$PWD/tailor-sift" ~/.agents/skills/tailor-sift
```

Requirements: Python 3.9+ (standard library only) and the `git`, `svn` or `hg` command-line tools for the repositories you scan.

## Use it

Ask your agent in plain words, for example:

> /tailor-sift Map my coding skills from ~/workspace and ~/oss. I commit as ada@work.example, ada.rossi@gmail.com and svn user a.rossi.

> /tailor-sift Refresh my skills catalog with what I did since the last update.

> /tailor-sift Here's a job ad (job.txt). Which of my skills and projects should go on a tailored CV?

The agent runs the scripts, reads the code behind the numbers, rates each skill against the [scoring rubric](references/scoring.md) and writes:

```
<out>/
├── signals.json, signals.md   raw numbers from sift.py
├── evidence/<source>.md       reading notes per repository, with paths and SHAs
├── skills.json                the catalog
└── SKILLS.md                  the rendered catalog
```

## Use the catalog from other tools

The scripts also work without an agent:

```bash
python3 scripts/sift.py --list-authors ~/workspace               # which identities are yours?
python3 scripts/sift.py -a you@example.com --out out ~/workspace  # numbers per repository
python3 scripts/tailor.py score out/skills.json                    # recompute scores after edits
python3 scripts/tailor.py render out/skills.json -o out/SKILLS.md
python3 scripts/tailor.py query out/skills.json --jd job.txt --top 25          # rank against a job ad
python3 scripts/tailor.py query out/skills.json --track BE --min-level B --format json
python3 scripts/tailor.py export out/skills.json --format jsonresume           # JSON Resume skills + projects
python3 scripts/tailor.py diff old/skills.json out/skills.json                 # what changed since last time
```

For a CV generator, the useful fields are `score`, `level`, `confidence`, `period`, `versions`, `aliases`, `tracks`, `visibility` (whether evidence can be cited), `ai_assistance` and `projects[].highlights`. See [assets/example-skills.json](assets/example-skills.json) for a complete, fictional example.

## How scores work

| | |
|---|---|
| Score | Weighted mix of depth (25%), sustain (20%), volume (15%), ownership (15%), impact (15%) and recency (10%). The agent rates the first five from 0 to 5 against anchored rubrics; the script computes recency and the score |
| Level | A 70+ (expert, sustained production use), B 50-69 (proficient, shipped), C below 50 (familiar, proof of concept or long ago) |
| Confidence | From how the work is tied to you (authored commits, merged upstream PRs, svn last-author, unversioned folders, self-reported) and how strong each piece of evidence is, minus a penalty for heavily AI-generated work |

Details and calibration examples: [references/scoring.md](references/scoring.md).

## Privacy

The catalog can contain employer internals and client names. Keep the output folder out of public repositories. The scripts only read repositories, strip credentials from remote URLs and never send repository content anywhere. Confidential projects carry a `public_name` that the `query` and `export` commands use automatically.
