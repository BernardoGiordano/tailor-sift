---
name: tailor-sift
description: Map a developer's real coding skills from their version-controlled folders (git, svn, mercurial) into an evidence-backed catalog where every skill has a 0-100 score, A/B/C level, confidence, period, tracks and evidence (file paths, commit SHAs), plus flagship projects, quotable metrics and a gap analysis against their CV. Output is skills.json (stable JSON Schema) and a readable SKILLS.md, ready for other tools such as tailored-CV generators. Use this whenever someone wants to inventory, audit or prove their programming skills from repositories, a workspace or commit history, build or refresh a skills knowledge base, find what their CV is missing or overclaims, or rank their skills against a job description to tailor a CV or application, even if they never say "skills catalog".
---

# Tailor Sift

Sift a developer's version history for the skills it proves, then tailor every CV from the result.

A CV should claim what the code can back up, no more and no less. Developers under-claim most of what they have done, because it is buried in thousands of commits, and over-claim things they touched once. This skill turns repositories into a calibrated, evidence-linked catalog that people and tools can trust.

`<skill-dir>` below means the folder that contains this file. The scripts need only Python 3.8+ and the VCS command-line tools (`git`, `svn`, `hg`) for the repositories at hand. They read repositories and never write to them.

## What you produce

```
<out>/                      default ./tailor-sift-out (ask the user where they want it)
├── signals.json, signals.md   raw numbers from sift.py (regenerable)
├── evidence/<source-id>.md    your reading notes per source, with paths and SHAs
├── skills.json                the product: the catalog, schema in references/skills.schema.json
└── SKILLS.md                  rendered view from tailor.py render; never edit it by hand
```

`skills.json` is the contract with downstream tools (CV generators, job matchers, dashboards). It has to validate. The computed fields (`score`, `level`, `confidence`, `confidence_label`, `factors.recency`, `src`, `visibility`, `span_years`) always come from `tailor.py score` and are never typed by hand. That is what keeps scores comparable across runs, people and agents. Read `assets/example-skills.json` once before writing your first catalog: it shows every field in use.

## Inputs

Ask once for whatever is missing, then work:

1. **Folders** (required): repositories or parent workspace folders that contain many repositories.
2. **Identities** (required): every email, name and svn username the person committed under: work, personal, old laptops, the GitHub noreply address. If the user is unsure, run `python3 <skill-dir>/scripts/sift.py --list-authors <folders>` and have them confirm which identities are theirs. A missed email silently erases years of work, so this matters more than anything else.
3. **Optional**: their current CV (enables the CV column and gap analysis), a GitHub or GitLab handle (public metrics), an existing skills catalog to seed from, which work is confidential (employer or client names under NDA), and the output folder.

Don't block on the optional ones.

## Workflow

### 1. Sift: collect the numbers

```bash
python3 <skill-dir>/scripts/sift.py -a ada@example.com -a a.rossi --out <out> ~/workspace ~/oss
python3 <skill-dir>/scripts/tailor.py init <out>/signals.json --name "Ada Rossi" -o <out>/skills.json
```

`sift.py` finds repositories (git, svn and hg working copies, up to `--depth 4`) and folders without version control. For each one it records the subject's commits, active days, languages touched, lines added, the directories and files they worked on most, dependency manifests with versions, bulk commits, AI-assistance markers and sampled commit messages. Useful flags: `--svn-scope root` logs the whole svn repository so every branch is covered (slower), `--svn-offline` uses last-author data when the server is unreachable, and `--since` limits the date range. `tailor.py init` creates the skeleton catalog with one source per repository, so source ids match the signals.

Read `signals.md` first. It tells you where the person's work actually is.

### 2. Scope: decide what counts

Go through the sources and fill in `name`, `context` (work, freelance, personal, community, education), `visibility` (public, private, confidential), `role` and `notes`. Exclude what isn't theirs: vendored code, copies of other repositories, vendor samples, forks without their commits, and bulk imports of someone else's code. Merge duplicates, such as two checkouts of the same repository or a branch checked out next to trunk. Write every exclusion into `caveats`, so a reader knows what was left out and why. See `references/method.md` sections 1 and 3 for attribution pitfalls (squash merges, svn last-author, shared team repositories).

### 3. Read the code: collect the evidence

This step is where the catalog gets its value. Commit counts say how much someone worked; only the code says what they did and how deep it went. For each in-scope source, starting with the biggest footprint:

- manifests and their history, for stack and version ranges ("Spring Boot 2.3 to 4.1")
- the directories and files the subject touched most (`subject.dirs`, `subject.top_files`)
- commit message themes by year, tests, CI, infrastructure, migrations and docs

Write `<out>/evidence/<source-id>.md` with the template in `references/method.md` section 5. Keep it factual and cite paths and SHAs, because every skill you later claim must point back to something here.

With many repositories, spend your attention unevenly: read the top sources in depth and give the long tail a manifest-plus-top-files skim. If your agent can run sub-agents in parallel, hand each one a source with the brief in `references/method.md` section 6. Otherwise work through them in order and keep the notes short.

### 4. Public signals (optional)

If the user gave a GitHub handle and `gh` is authenticated, collect stars, release downloads, merged upstream PRs and PRs reviewed or merged as maintainer. Use read-only calls, listed in `references/method.md` section 7. Record them as `metrics` (with `as_of` and `source`) and as `upstream-pr` evidence.

### 5. Write skills.json

Open `references/scoring.md` and `references/taxonomy.md` now.

- **Skills**: a skill is something a hiring manager would search for or a CV line could claim: a language, framework, platform, protocol, practice, capability (for example "legacy modernization" or "multi-tenant SaaS architecture"), domain, or leadership behavior. Follow the id, naming and granularity rules in taxonomy.md, and add `aliases` that job ads use, because they drive job-description matching.
- **Factors**: rate `depth`, `sustain`, `volume`, `ownership` and `impact` from 0 to 5 against the rubric. Be calibrated, not generous. The score decides what goes on a CV: an inflated score gets someone into an interview they can't pass, and a deflated one hides real expertise. Rate the evidence you saw, not what seems likely.
- **Evidence**: at least one item per skill, each with `what`, `attribution`, `strength` and `refs`. Self-reported skills are allowed, but they say so and score low on confidence.
- **Projects**: the flagship stories, with a one-sentence `summary` and CV-ready `highlights`. Each highlight must trace back to evidence. Give confidential projects a `public_name` that says what the project is without naming the client.
- **Metrics**: only numbers with a source. Set `verified: false` when the number comes from the user's word.
- **AI assistance**: set `ai_assistance` on sources, projects and skills from co-author trailers, AI config files and the shape of the history. With `heavy`, the honest claim is design, specification, review and integration, and the scorer lowers confidence. See method.md section 9.
- **CV comparison** (if a CV was given): set `cv` on each skill (`yes`, `partial`, `no`), and add `cv.claims_to_verify` for claims the evidence contradicts or can't support (overclaims, outdated numbers, wrong version ranges). See method.md section 8.
- **Caveats**: limits of the method, AI assistance, NDA concerns, folders that could not be attributed.

### 6. Score, validate, render

```bash
python3 <skill-dir>/scripts/tailor.py score <out>/skills.json      # writes computed fields in place
python3 <skill-dir>/scripts/tailor.py validate <out>/skills.json
python3 <skill-dir>/scripts/tailor.py render <out>/skills.json -o <out>/SKILLS.md
```

Fix every error. Read the warnings: they flag factors that contradict the period, or deep claims that rest on weak evidence. Then look at the rendered tables and ask whether the ranking matches what you saw in the code. If a skill looks wrong, change its factors or evidence and score again; never edit the computed numbers.

### 7. Report back

Keep it short: skills per level, the top skills per track, the biggest CV gaps, claims to verify, the main caveats, and the paths to `SKILLS.md` and `skills.json`. If the catalog holds confidential details, say so and suggest keeping `<out>` out of public repositories.

## Updating an existing catalog

When `skills.json` already exists, update it instead of starting over. Rerun `sift.py` (optionally with `--since` set to the previous `as_of`), read only what changed, extend periods and evidence, set the new `as_of`, and keep skill ids stable so downstream tools and history keep working. Run `score`, then `python3 <skill-dir>/scripts/tailor.py diff old.json new.json` to show what moved. Recency changes with `as_of`, so some scores shift even without new work.

To seed from a catalog in another format (markdown tables, a spreadsheet), follow method.md section 10.

## Tailoring: using the catalog

These commands make a catalog usable by people and by CV-generation tools:

```bash
# rank skills against a job ad; reports matched terms, relevant projects and terms no skill covers
python3 <skill-dir>/scripts/tailor.py query skills.json --jd job.txt --min-confidence 0.5 --top 30
python3 <skill-dir>/scripts/tailor.py query skills.json --track BE --min-level B --format json
# JSON Resume "skills" and "projects" sections; confidential projects use public_name
python3 <skill-dir>/scripts/tailor.py export skills.json --format jsonresume --min-level B
python3 <skill-dir>/scripts/tailor.py export skills.json --format csv
```

When you write a tailored CV from the catalog:

- Pick skills by job relevance first, then score × confidence. Lead with the A-level skills the job asks for.
- Let level drive wording: A gets "expert in" or "N years of production work with", B gets "shipped with" or "proficient", and C is "familiar with" or left out.
- Low-confidence skills need the user's confirmation before they appear on a CV.
- Never name confidential sources or clients. Use `public_name`. `--citable` keeps only skills and projects with public evidence.
- For heavily AI-assisted work, describe what the person designed, specified and reviewed.
- Quote only metrics with `verified: true`, unless the user confirms the others.

## Ground rules

- **Evidence over claims.** Every skill points to something real. When in doubt, lower the factor and say why in `notes`.
- **Read-only.** Never modify the repositories. Don't push, commit or change VCS configuration.
- **Privacy.** The catalog may contain employer internals and client names. Keep it local, don't send repository content to external services, and use only the read-only public API calls in method.md for public metrics.
- **Honesty about method.** If a source could only be attributed indirectly (svn last-author, unversioned folders, self-reported), the attribution field says so and confidence reflects it.
