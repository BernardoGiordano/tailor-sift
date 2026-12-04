# Scoring rubric

`tailor.py score` turns the factors you rate into `score`, `level` and `confidence`. This file is the rubric for rating the factors and the exact rules the script applies. Rate each factor from what you saw in the evidence. When you hesitate between two values, take the lower one and write the reason in the skill's `notes`.

## Contents

1. Factors you rate (depth, sustain, volume, ownership, impact)
2. Recency (computed)
3. Score and level
4. Confidence (computed from evidence)
5. Calibration examples
6. Common mistakes

## 1. Factors you rate (integers 0-5)

### depth (weight 0.25): how hard and how deep the work was

| Value | Anchor |
|---|---|
| 0 | Mentioned or installed, no real use |
| 1 | Configuration tweaks, copy-paste usage, trivial scripts |
| 2 | Routine use of common features (CRUD endpoints, standard components, simple queries) |
| 3 | Solid, non-trivial use: designed features, debugged tricky problems, used advanced features |
| 4 | Advanced: architecture decisions, performance or concurrency work, migrations across major versions, extending the tool (plugins, custom modules) |
| 5 | Expert: authored a library, framework or engine that others use, internals-level work (upstream patches, drivers, protocol implementations), novel solutions |

### sustain (weight 0.20): how long it was really used

Count active periods, not the span from first to last use. Three short bursts between 2016 and 2026 are not ten years.

| Value | Anchor |
|---|---|
| 0 | A day, one-off |
| 1 | Weeks |
| 2 | Months, under a year |
| 3 | 1-2 years |
| 4 | 2-5 years |
| 5 | 5+ years |

### volume (weight 0.15): how much work

Judge it relative to the skill: 30 commits of Dockerfiles is a lot, while 30 commits of Java is little. Ignore bulk imports and generated files.

| Value | Anchor |
|---|---|
| 0 | One or two touches |
| 1 | A handful of commits or files |
| 2 | A feature's worth (tens of commits, or a small project) |
| 3 | A component or a whole small project (around 100+ commits or several thousand lines) |
| 4 | Several projects, or a large part of a big system (hundreds of commits) |
| 5 | A major share of a large codebase, or many projects (around 1,000+ commits) |

### ownership (weight 0.15): how much of it was theirs

| Value | Anchor |
|---|---|
| 0 | Drive-by: the code is someone else's |
| 1 | Minor edits in someone else's code |
| 2 | Contributor on a team project |
| 3 | Owner of a component or feature |
| 4 | Main author or lead of the project or module |
| 5 | Creator and sole or lead maintainer who made the decisions |

### impact (weight 0.15): where it ran and who relied on it

Impact describes the system, ownership describes the person's share of it. A small contributor to a critical system gets high impact and low ownership.

| Value | Anchor |
|---|---|
| 0 | Never ran outside their machine |
| 1 | Toy, exercise, coursework |
| 2 | Internal tool, proof of concept, demo, small personal site |
| 3 | Shipped to real users, production at modest scale |
| 4 | Business-critical production or sizable scale: paying customers, many users, a public package with real adoption |
| 5 | Widely adopted or high-stakes: large user base, millions of downloads, critical infrastructure |

## 2. Recency (computed, weight 0.10)

The script computes it from `period.end` and the catalog's `as_of`. A bare year means the end of that year, and a year-month means the end of that month.

| Years since last use | recency |
|---|---|
| still in use (`"present"`) or under 1 | 5 |
| under 2 | 4 |
| under 4 | 3 |
| under 6 | 2 |
| under 10 | 1 |
| 10 or more | 0 |

## 3. Score and level

```
score = round(100 × Σ weight × factor / 5)
```

| Level | Score | Meaning | CV wording |
|---|---|---|---|
| A | 70+ | Expert: sustained production use | "expert in", "N years of production work with" |
| B | 50-69 | Proficient: shipped in real work | "shipped with", "proficient" |
| C | below 50 | Familiar: proof of concept, brief, small or long ago | "familiar with", or left off |

You can override the weights with `scoring.weights` in skills.json; they must sum to 1. For example, a career-changer's CV might weight recency higher. Keep the defaults unless the user asks, because changing them changes every score and breaks comparison with earlier runs.

## 4. Confidence (computed from evidence)

Confidence answers one question: how sure are we that the person really has this skill at this score? Each evidence item gets a value:

```
value = attribution base × strength multiplier
```

| attribution | base | Use when |
|---|---|---|
| `authored` | 0.90 | Commits authored by the subject, and you read the code |
| `upstream-pr` | 0.90 | A PR merged into someone else's repository, or maintainer activity, confirmed through the hosting API |
| `co-authored` | 0.75 | The subject is a `Co-authored-by` on someone else's commits, or the work is shared and can't be separated |
| `last-author` | 0.65 | Only "who last changed this file" is known (svn info, blame), not the full history |
| `manifest-only` | 0.45 | A dependency or tool appears in a manifest the subject touched, but no code by them uses it |
| `unversioned` | 0.40 | A folder without version control, presumed theirs |
| `self-reported` | 0.30 | The user says so, with no repository evidence |

| strength | multiplier | Use when |
|---|---|---|
| `strong` | 1.00 | Many commits over time, or a whole component authored, and the code was inspected |
| `medium` | 0.85 | Targeted edits, or code inspected only briefly |
| `weak` | 0.65 | Few commits, bulk imports, version bumps, or inferred from file types only |

```
confidence = best value
           + 0.05 for each additional independent source with value ≥ 0.5 (at most +0.10)
           − 0.10 if the skill's ai_assistance is "heavy"
           clamped to 0.05-0.99
```

Labels: **high** is 0.75 or more, **medium** is 0.50 or more, **low** is below 0.50.

Commits that the subject authored with an AI agent as co-author are still `authored`. Record the agent's share in `ai_assistance` instead.

`confidence_override: {"value": 0.8, "reason": "..."}` is for evidence the formula cannot see, such as a certification ID or a recorded conference talk. Never use it to rescue a weak claim.

## 5. Calibration examples

All examples are synthetic. Use them to check that your ratings land where they should.

| Situation | depth | sustain | volume | ownership | impact | recency | score | level |
|---|---|---|---|---|---|---|---|---|
| Main backend language for 7 years as lead of a production SaaS | 4 | 5 | 5 | 4 | 4 | 5 | 89 | A |
| Creator of a popular open-source library in the language, 5+ years | 5 | 5 | 4 | 5 | 5 | 5 | 97 | A |
| Writes Dockerfiles in every project for 6 years, nothing advanced | 2 | 5 | 3 | 3 | 3 | 5 | 67 | B |
| Message broker introduced 2 years ago, team contributor, in production | 3 | 3 | 2 | 3 | 4 | 5 | 64 | B |
| Main author of a two-person university thesis project, 1 year, 8 years ago | 3 | 2 | 3 | 4 | 1 | 1 | 49 | C |
| Hackathon mobile app 6 years ago | 2 | 1 | 2 | 4 | 1 | 2 | 39 | C |
| Personal web app built in 3 months, mostly by an AI agent | 2 | 1 | 2 | 5 | 1 | 5 | 48 | C |

## 6. Common mistakes

- **Using the span as sustain.** First-to-last use is `span_years`, which the script computes. Sustain is how long the skill was actually used.
- **Counting bulk work as volume.** Initial imports, generated code, vendored SDKs and mass reformatting don't count.
- **Rating depth from manifests.** A dependency in `pom.xml` proves the project used it, not that the subject did. Find their code that uses it, or mark the evidence `manifest-only`.
- **Giving the team's impact as ownership.** Impact is about the system. Ownership is the person's share of it.
- **Treating version bumps as use.** A commit that only changes `"react": "^18"` to `"^19"` shows maintenance, not React depth.
- **Inflating siblings.** "Spring Web", "Spring MVC" and "REST APIs" from the same evidence shouldn't all be rated A. Merge them, or rate the minor ones by their own evidence.
- **Optimism under uncertainty.** If two values fit, take the lower one. The user can always add evidence and score again.
