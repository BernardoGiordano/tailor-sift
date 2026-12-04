# Method: from repositories to evidence

## Contents

1. Identities and attribution
2. Reading signals.json
3. Scoping sources
4. Reading a source
5. Evidence note template
6. Brief for parallel readers
7. Public signals (GitHub)
8. Comparing against a CV
9. AI assistance
10. Seeding from an existing catalog
11. Privacy

## 1. Identities and attribution

Attribution comes first: everything else rests on correctly deciding which work is the subject's.

- **Collect every identity.** Run `sift.py --list-authors <folders>` and look for the person's work email, personal email, old addresses, `name@laptop.local` style addresses from unconfigured machines, the GitHub noreply address (`12345+handle@users.noreply.github.com`) and svn usernames. Confirm the list with the user.
- **Matching** is a case-insensitive substring of `name <email>` (git, hg) or the username (svn). Pass specific strings: `ada@example.com` rather than `ada`, which would also match "Adam" and "Adair".
- **git `.mailmap`** is honored, so a repository that maps old addresses to one identity is handled automatically.
- **Squash merges** make the person who merged the PR the author of the squashed commit. On GitHub or GitLab projects, check PR authors through the API before crediting or dismissing work.
- **Cherry-picks and rebases** can duplicate commits across branches; `--all` counts each commit object once, but the same change may appear twice under different SHAs.
- **Migrations between VCSs** keep authors only when done with an authors map (git-svn, hg-git). Otherwise the whole history becomes one "initial import" commit by whoever migrated it. Look for the original repository.
- **svn last-author data** (`svn info -R`, what `--svn-offline` uses) only says who last changed each file. It under-credits files the person wrote and others later touched, and over-credits trivial last edits. Use `svn log` whenever the server is reachable and mark last-author-only evidence as `last-author`.
- **Shared team repositories**: credit a feature to the person only where their commits show it. A file being in a repository they committed to is not enough.
- **Bots and automation**: dependency bots, CI data refreshes and release scripts can commit under the person's identity. Exclude them from volume, as with scheduled "chore: update data" commits.

## 2. Reading signals.json

For each repository (`repos[]`):

| Field | Use it for |
|---|---|
| `subject.commits`, `commits_total`, `share` | volume and ownership |
| `subject.active_days`, `active_months`, `per_year` | sustain: real activity, not just the span |
| `subject.languages`, `extensions` (commits touching, files, lines added) | which languages they actually wrote |
| `subject.dirs`, `subject.top_files` | where to read code |
| `subject.bulk_commits` | imports, generated code, mass reformatting: check before excluding (an import of their own code from another VCS still counts, attributed through the original) |
| `subject.messages_sample`, `empty_message_share` | features and themes over time; many empty messages mean you must infer from code |
| `manifests[]` (deps with versions, `touched_by_subject`) | stack, versions, who maintained dependencies |
| `ai` (config files, co-author markers, share) | starting point for `ai_assistance` |
| `tags.by_subject` | release management |
| `top_authors`, `contributors` | team size and the person's place in it |
| `last_author` (svn) | files whose last change is theirs |
| `svn_projects` (svn) | per-branch or per-project breakdown, the svn equivalent of separate repositories |
| `tree` | the whole repository's composition, to compare with the person's footprint |

`unversioned[]` lists folders without version control: their file types, modification dates and manifests. Authorship is unproven, so ask the user, or use `unversioned` attribution.

For large svn repositories, `--svn-scope root` can take a long time; run `sift.py` per repository and use `--since` for updates.

## 3. Scoping sources

Exclude, and record the reason in `caveats` or the source `notes`:

- vendored code: `libs/`, `third_party/`, copied SDKs (look for upstream LICENSE files, foreign copyright headers, a single bulk commit)
- copies of other repositories ("project-copy", "project-old", zip extractions)
- vendor samples and tutorials checked out for reference
- forks without the person's commits
- generated code and build output that slipped into version control

Merge duplicates into one source: two checkouts of the same repository, a release tag checked out next to trunk, a mirror. For svn, separate checkouts of different branches of one repository are usually one source with several `svn_projects`.

## 4. Reading a source

Work from the outside in, and stop when the skills and their depth are clear:

1. **README and docs**: purpose, users, architecture notes, ADRs.
2. **Manifests**: dependencies and versions. For version ranges over time:
   - git: `git log --format='%h %ad' --date=short -- pom.xml`, then `git show <sha>:pom.xml | grep -A1 spring-boot`
   - svn: `svn log -q <url>/pom.xml`, then `svn cat -r <rev> <url>/pom.xml`
3. **Structure**: `git ls-files | sed 's|/[^/]*$||' | sort | uniq -c | sort -rn | head -40`
4. **The person's own work**: the `top_files` and `dirs` from signals, plus
   - `git log --author=<email> --date=short --format='%h %ad %s' | head -100`
   - `git log --author=<email> --stat -- <dir> | head -200`
   - `git show <sha> --stat`, then read the interesting diffs
   - svn: `svn log -v --search <user> -l 100 <url>`
5. **Quality and delivery**: tests (frameworks, how much, what kind), CI, Dockerfiles, deploy scripts, migrations, monitoring.

What to note:

- architecture and patterns (multi-tenancy, event-driven, plugins, layering)
- non-trivial features and how they were built
- integrations: external APIs, protocols, SDKs
- data: schemas, migrations, query complexity
- security: authentication, crypto, hardening
- performance, concurrency, memory
- testing approach and coverage
- build, release and operations
- domain knowledge embodied in the code
- docs, ADRs, specs, runbooks
- leadership traces: reviews, merges of others' work, release tags, onboarding docs

Cite paths and SHAs; don't paste large code blocks into notes.

## 5. Evidence note template

Write one file per source at `<out>/evidence/<source-id>.md`:

```markdown
# <source name> (<source-id>)

- Context: work | freelance | personal | community | education. Visibility: public | private | confidential
- Role: <what the person was on this project>
- Activity: YYYY-MM to YYYY-MM, <n> of <N> commits (<share>), busiest years <...>
- AI assistance: none | some | heavy, because <markers seen>
- Scope decisions: excluded <path> (vendored SDK), <sha> (bulk import of generated client)

## Stack
- <Technology> <version range> (<manifest path>, bumped by the person in <sha>, <sha>)

## What the person built
- <Component or feature>: <what and how, one or two lines> (<paths>, <SHAs>), strength strong | medium | weak

## Skills evidenced
| Skill | What | Refs | Attribution | Strength |
|---|---|---|---|---|
| Spring Security | JWT bearer filter, method-level authorization | `security/JwtFilter.java`, a1b2c3d | authored | strong |

## Metrics and impact
- <number> (<where it comes from>, as of <date>)

## Caveats
- <anything that limits these conclusions>
```

## 6. Brief for parallel readers

If your agent can run sub-agents, give each one a single source with this brief. Fill in the angle brackets.

```text
You are reading one repository to collect evidence of a developer's skills. Read only; never modify the repository.

Repository: <path>   VCS: <git|svn|hg>   Source id: <source-id>
The developer's identities: <emails and usernames>
What sift.py found: <commits n of N, period, top languages, top dirs and files, bulk commits, AI markers>
Excluded paths: <vendored or generated paths>

1. Read the README, the manifests and the directory structure.
2. Read the code the developer wrote or changed most (their top files and dirs; `git log --author`).
3. Note the stack with version ranges, what they built and how, tests, CI and deployment,
   the domain, and signs of AI-agent assistance.
4. Credit them only with work their commits show, not everything in the repository.

Write <out>/evidence/<source-id>.md using this template:
<paste the template from section 5>

Then reply with a list of skills, one per line: name | what | refs | attribution | strength.
Keep the notes factual and cite paths and SHAs.
```

## 7. Public signals (GitHub)

Use only the handle the user gave you, read-only endpoints and public data. With `gh` authenticated:

```bash
H=<handle>
gh api "users/$H/repos?per_page=100&page=1" --jq '.[] | {name, fork, stars: .stargazers_count, pushed_at}'
gh api "repos/<owner>/<repo>" --jq '{stars: .stargazers_count, forks: .forks_count}'
gh api "repos/<owner>/<repo>/releases?per_page=100" --jq '[.[].assets[].download_count] | add'
# PRs to repositories the person doesn't own, and how many were merged
gh api -X GET search/issues -f q="author:$H type:pr -user:$H" --jq '.total_count'
gh api -X GET search/issues -f q="author:$H type:pr is:merged -user:$H" --jq '.items[] | {repo: .repository_url, title}'
# maintainer activity on their own projects
gh api -X GET search/issues -f q="repo:<owner>/<repo> type:pr is:merged -author:$H reviewed-by:$H" --jq '.total_count'
gh api -X GET search/issues -f q="repo:<owner>/<repo> commenter:$H" --jq '.total_count'
```

`--paginate` can stop after the first page in some setups, so page explicitly with `per_page=100&page=N` when counts matter. Search results are capped at 1,000 items.

Record each number as a metric with `source` and `as_of`. Note what it does and doesn't count: release downloads exclude source archives and mirrors, Docker Hub pulls include CI pulls, and npm download stats cover a limited time window.

## 8. Comparing against a CV

1. Extract the CV's claims verbatim into a working list: skills, years of experience, version ranges, numbers, responsibilities.
2. For each catalog skill, set `cv` to `yes` (named), `partial` (implied or covered by a broader line) or `no`.
3. For each claim, check the evidence. Add a `cv.claims_to_verify` entry when:
   - the history contradicts it ("Angular 12 to 20" when the earliest Angular in any repository is 14)
   - "N years" is longer than the evidence span
   - a number is outdated (update it with the current, sourced value)
   - no repository shows it at all (it may still be true: ask the user, or keep it as `self-reported`)
4. Strong skills (A or B) with `cv: no` become the "missing from the CV" list in the rendered gap analysis.

## 9. AI assistance

Signals:

- `Co-authored-by` trailers naming an AI tool, and "Generated with ..." lines in commit messages
- AI configuration files: `CLAUDE.md`, `AGENTS.md`, `.claude/`, `.cursor/`, `.github/copilot-instructions.md`, `.kilocode/` and similar
- a sudden jump in lines per commit or commits per day, uniform style across languages the person never used before, and planning or spec documents written for an agent

Levels:

- `none`: no signals
- `some`: autocomplete or occasional agent help; the person clearly wrote and shaped the code
- `heavy`: most of the code was produced by an agent from the person's briefs and reviews

With `heavy`, the person's design, specification, review and integration skills are real and can be claimed. Hands-on depth in the implementation technology is not proven by that code. Keep `depth` honest and let the confidence penalty apply. Note it in `caveats` so CV wording follows.

## 10. Seeding from an existing catalog

If the user already has a catalog (markdown tables from an earlier analysis, a spreadsheet, an older skills.json):

1. Import each row as a skill. Keep its evidence text as evidence items, with `refs` where the old catalog had paths or SHAs.
2. Map its labels: an old "level" or "strength" informs your factors, and its method notes tell you the `attribution` (for example "last author of each file" means `last-author`).
3. Copy projects, metrics, CV findings and caveats across.
4. Verify the most important rows against the repositories, refresh periods and versions, and set `as_of` to today.
5. Keep its naming where it is sensible, so the user recognizes their catalog.

## 11. Privacy

- The catalog and evidence notes can contain employer internals, client names and private repository details. Keep `<out>` local, and add it to `.gitignore` if it sits inside a repository that could become public.
- Don't send repository content to external services. Public-metric calls send only the public handle and public repository names.
- `sift.py` strips credentials from remote URLs. Don't copy tokens, passwords or `.env` contents into notes.
- Use `public_name` for confidential sources and projects; the `query` and `export` outputs apply it automatically.
