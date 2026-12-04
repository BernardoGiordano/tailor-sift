#!/usr/bin/env python3
"""
tailor.py: everything downstream of skills.json, the tailor-sift catalog.

    python3 tailor.py init signals.json --name "Ada Lovelace" -o skills.json   # skeleton with sources
    python3 tailor.py score skills.json            # compute recency, score, level, confidence (in place)
    python3 tailor.py validate skills.json         # structural and consistency checks
    python3 tailor.py render skills.json -o SKILLS.md
    python3 tailor.py query skills.json --jd job.txt --track BE --min-level B --top 25
    python3 tailor.py export skills.json --format jsonresume --min-level B -o resume-skills.json
    python3 tailor.py diff old/skills.json new/skills.json

Standard library only. The scoring rules live in references/scoring.md; this file implements them.
"""
import argparse
import csv
import datetime
import io
import json
import re
import sys

SCHEMA_VERSION = "1.0"

WEIGHTS = {"depth": 0.25, "sustain": 0.20, "volume": 0.15, "ownership": 0.15, "impact": 0.15, "recency": 0.10}
AGENT_FACTORS = ("depth", "sustain", "volume", "ownership", "impact")
LEVELS = [("A", 70), ("B", 50), ("C", 0)]
LEVEL_LABELS = {"A": "Expert", "B": "Proficient", "C": "Familiar"}
LEVEL_RANK = {"A": 3, "B": 2, "C": 1}
ATTRIBUTION = {"authored": 0.90, "upstream-pr": 0.90, "co-authored": 0.75, "last-author": 0.65,
               "manifest-only": 0.45, "unversioned": 0.40, "self-reported": 0.30}
STRENGTH = {"strong": 1.0, "medium": 0.85, "weak": 0.65}
CONTEXTS = {"work", "freelance", "personal", "community", "education", "unknown"}
VISIBILITY = {"public", "private", "confidential", "unknown"}
VIS_RANK = {"public": 3, "private": 2, "confidential": 1, "unknown": 1}
VCS = {"git", "svn", "hg", "none", "api"}
AI = {"none", "some", "heavy", "unknown"}
CV = {"yes", "partial", "no", "unknown"}
ID_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")

DEFAULT_TRACKS = [
    {"id": "BE", "name": "Backend"}, {"id": "FE", "name": "Frontend"}, {"id": "FS", "name": "Full stack"},
    {"id": "MOB", "name": "Mobile"}, {"id": "DATA", "name": "Data"}, {"id": "AI", "name": "AI / ML"},
    {"id": "OPS", "name": "DevOps / platform"}, {"id": "SEC", "name": "Security"},
    {"id": "EMB", "name": "Embedded / systems"}, {"id": "INT", "name": "Integrations"},
    {"id": "QA", "name": "Quality / testing"}, {"id": "LEAD", "name": "Leadership"},
]
DEFAULT_CATEGORIES = [
    ("languages", "Programming languages"), ("backend", "Backend frameworks and libraries"),
    ("frontend", "Frontend"), ("mobile", "Mobile"), ("architecture", "Architecture and design"),
    ("data", "Data and persistence"), ("messaging", "Messaging and real time"),
    ("integrations", "Third-party integrations and APIs"), ("ai-ml", "AI and machine learning"),
    ("systems", "Embedded and systems programming"), ("graphics", "Graphics and games"),
    ("security", "Security and identity"), ("testing", "Testing and quality"),
    ("tooling", "Build, tooling and developer experience"), ("devops", "DevOps, cloud and operations"),
    ("domain", "Business domains"), ("leadership", "Leadership, collaboration and communication"),
]

# Common technology terms, used only to report job-description terms that no skill covers.
TECH_TERMS = """Java Kotlin Scala Groovy Python Go Golang Rust C C++ C# .NET F# Swift Objective-C Ruby PHP Perl Elixir
Erlang Haskell Clojure Dart Lua R Julia MATLAB TypeScript JavaScript Node.js Deno Bun SQL PL/SQL Bash PowerShell
Spring Spring Boot Quarkus Micronaut Jakarta EE Hibernate JPA Django Flask FastAPI Rails Laravel Symfony NestJS
ASP.NET Gin Actix React Angular Vue Svelte Next.js Nuxt Redux RxJS Tailwind Bootstrap Material UI Storybook Webpack Vite
Flutter React Native SwiftUI Jetpack Compose Android iOS Electron MySQL MariaDB PostgreSQL Oracle SQL Server SQLite
MongoDB Cassandra Redis Elasticsearch OpenSearch DynamoDB Neo4j ClickHouse Snowflake BigQuery Databricks Spark Hadoop
Kafka RabbitMQ ActiveMQ NATS Pulsar MQTT gRPC GraphQL REST SOAP WebSocket WebRTC SIP Asterisk Express.js Docker Kubernetes Helm
Terraform Ansible Pulumi AWS Azure GCP Google Cloud Lambda Serverless CloudFormation Jenkins GitHub Actions GitLab CI
CircleCI ArgoCD Prometheus Grafana Datadog Sentry OpenTelemetry ELK Linux Nginx Microservices DDD Event-driven CQRS
Event Sourcing OAuth OIDC JWT SAML Keycloak LDAP TLS OWASP ISO 27001 SOC 2 GDPR JUnit Mockito Testcontainers pytest Jest
Vitest Cypress Playwright Selenium TDD BDD Maven Gradle npm Git Agile Scrum Kanban CI/CD LLM RAG LangChain PyTorch
TensorFlow scikit-learn pandas NumPy MLOps OpenAI Claude Embedded RTOS FreeRTOS Zephyr ARM Yocto OpenGL Vulkan Unity
Unreal Salesforce Apex SAP Stripe Twilio Figma""".split()
MULTIWORD_TERMS = ["Spring Boot", "Jakarta EE", "Material UI", "React Native", "Jetpack Compose", "SQL Server",
                   "Google Cloud", "GitHub Actions", "GitLab CI", "Event Sourcing", "ISO 27001", "SOC 2"]


# ---------------------------------------------------------------- io

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path == "-":
        sys.stdout.write(text)
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def emit(text, out):
    if out and out != "-":
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def parse_date(s, end=False):
    """'2024' -> 2024-12-31 if end else 2024-01-01; 'present' -> None."""
    if not s or s == "present":
        return None
    parts = [int(p) for p in s.split("-")]
    y = parts[0]
    m = parts[1] if len(parts) > 1 else (12 if end else 1)
    if len(parts) > 2:
        d = parts[2]
    elif end:
        d = (datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).day
    else:
        d = 1
    return datetime.date(y, m, d)


def as_of(data):
    try:
        return parse_date(data.get("as_of")) or datetime.date.today()
    except (ValueError, TypeError):
        return datetime.date.today()


def index(items):
    return {x.get("id"): x for x in items or [] if isinstance(x, dict)}


def weights(data):
    w = dict(WEIGHTS)
    w.update((data.get("scoring") or {}).get("weights") or {})
    return w


# ---------------------------------------------------------------- scoring

def recency_factor(period, ref):
    end = period.get("end")
    if end == "present":
        return 5
    try:
        d = parse_date(end, end=True)
    except (ValueError, TypeError):
        return 0
    if d is None:
        return 0
    years = (ref - d).days / 365.25
    for limit, value in ((1, 5), (2, 4), (4, 3), (6, 2), (10, 1)):
        if years < limit:
            return value
    return 0


def span_years(period, ref):
    try:
        start = parse_date(period.get("start"))
        end = ref if period.get("end") == "present" else parse_date(period.get("end"), end=True)
    except (ValueError, TypeError):
        return None
    if not start or not end:
        return None
    return round(max(0.0, (end - start).days / 365.25), 1)


def evidence_value(ev):
    return ATTRIBUTION.get(ev.get("attribution"), 0.3) * STRENGTH.get(ev.get("strength"), 0.65)


def confidence(skill):
    ov = skill.get("confidence_override")
    if isinstance(ov, dict) and isinstance(ov.get("value"), (int, float)):
        return round(max(0.0, min(1.0, ov["value"])), 2)
    evs = [e for e in skill.get("evidence") or [] if isinstance(e, dict)]
    if not evs:
        return 0.0
    vals = [evidence_value(e) for e in evs]
    best = max(vals)
    sources = {e.get("source_id") or f"_self{i}" for i, e in enumerate(evs) if evidence_value(e) >= 0.5}
    c = best + 0.05 * min(max(len(sources) - 1, 0), 2)
    if skill.get("ai_assistance") == "heavy":
        c -= 0.10
    return round(max(0.05, min(0.99, c)), 2)


def confidence_label(c):
    return "high" if c >= 0.75 else "medium" if c >= 0.5 else "low"


def level_of(score):
    return next(lv for lv, floor in LEVELS if score >= floor)


def src_code(source):
    ctx, vis = source.get("context"), source.get("visibility")
    if ctx == "work":
        return "W"
    if ctx == "freelance":
        return "F"
    if ctx == "education":
        return "U"
    return "O" if vis == "public" else "P"


def compute(data):
    ref = as_of(data)
    w = weights(data)
    sources = index(data.get("sources"))
    for s in data.get("skills") or []:
        f = s.setdefault("factors", {})
        f["recency"] = recency_factor(s.get("period") or {}, ref)
        total = sum(w[k] * min(5, max(0, f.get(k) or 0)) / 5 for k in w)
        s["score"] = int(round(100 * total))
        s["level"] = level_of(s["score"])
        s["confidence"] = confidence(s)
        s["confidence_label"] = confidence_label(s["confidence"])
        span = span_years(s.get("period") or {}, ref)
        if span is not None:
            s["span_years"] = span
        evs = s.get("evidence") or []
        srcs = [sources[e["source_id"]] for e in evs if e.get("source_id") in sources]
        s["src"] = sorted({src_code(x) for x in srcs}, key="WFOPU".index)
        vis = max((VIS_RANK.get(x.get("visibility"), 1) for x in srcs), default=2)
        s["visibility"] = {3: "public", 2: "private", 1: "confidential"}[vis]
    data["scoring"] = {"weights": w, "levels": {lv: floor for lv, floor in LEVELS},
                       "computed_at": datetime.date.today().isoformat()}
    return data


# ---------------------------------------------------------------- validation

def validate(data):
    errors, warnings = [], []
    E = errors.append
    W = warnings.append

    if not str(data.get("schema_version", "")).startswith("1."):
        E(f"schema_version must be 1.x (got {data.get('schema_version')!r})")
    if not (data.get("subject") or {}).get("name"):
        E("subject.name is required")
    if not DATE_RE.match(str(data.get("as_of", ""))):
        E("as_of must be a date like 2026-12-03")
    w = weights(data)
    if abs(sum(w.values()) - 1) > 0.01 or set(w) != set(WEIGHTS):
        E(f"scoring.weights must have keys {sorted(WEIGHTS)} summing to 1")

    tracks = {t.get("id") for t in data.get("tracks") or DEFAULT_TRACKS}
    sources = index(data.get("sources"))
    projects = index(data.get("projects"))
    skills = index(data.get("skills"))

    def check_ids(kind, items):
        seen = set()
        for i, x in enumerate(items or []):
            xid = x.get("id") if isinstance(x, dict) else None
            if not xid or not ID_RE.match(str(xid)):
                E(f"{kind}[{i}]: id {xid!r} must be lowercase kebab-case")
            elif xid in seen:
                E(f"{kind}: duplicate id {xid!r}")
            seen.add(xid)

    def check_period(where, p, required=True):
        if not p:
            if required:
                E(f"{where}: period is required")
            return
        st, en = p.get("start"), p.get("end")
        if not DATE_RE.match(str(st or "")):
            E(f"{where}: period.start {st!r} must be YYYY, YYYY-MM or YYYY-MM-DD")
            return
        if en != "present" and not DATE_RE.match(str(en or "")):
            E(f"{where}: period.end {en!r} must be a date or 'present'")
            return
        try:
            if en != "present" and parse_date(st) > parse_date(en, end=True):
                E(f"{where}: period.start is after period.end")
        except ValueError as ex:
            E(f"{where}: bad date ({ex})")

    def check_enum(where, value, allowed, required=False):
        if value is None:
            if required:
                E(f"{where} is required ({'/'.join(sorted(allowed))})")
        elif value not in allowed:
            E(f"{where}: {value!r} not in {'/'.join(sorted(allowed))}")

    check_ids("sources", data.get("sources"))
    check_ids("projects", data.get("projects"))
    check_ids("skills", data.get("skills"))
    check_ids("metrics", data.get("metrics"))

    for s in data.get("sources") or []:
        where = f"source {s.get('id')}"
        if not s.get("name"):
            E(f"{where}: name is required")
        check_enum(f"{where}: context", s.get("context"), CONTEXTS, True)
        check_enum(f"{where}: visibility", s.get("visibility"), VISIBILITY, True)
        check_enum(f"{where}: vcs", s.get("vcs"), VCS, True)
        check_enum(f"{where}: ai_assistance", s.get("ai_assistance"), AI)
        if s.get("context") == "unknown" or s.get("visibility") == "unknown":
            W(f"{where}: context/visibility still 'unknown'; set them so CV tools know what is citable")
        if s.get("period"):
            check_period(where, s["period"], False)

    for p in data.get("projects") or []:
        where = f"project {p.get('id')}"
        if not p.get("name"):
            E(f"{where}: name is required")
        for sid in p.get("source_ids") or []:
            if sid not in sources:
                E(f"{where}: unknown source_id {sid!r}")
        for kid in p.get("skills") or []:
            if kid not in skills:
                E(f"{where}: unknown skill {kid!r}")
        for t in p.get("tracks") or []:
            if t not in tracks:
                E(f"{where}: unknown track {t!r}")
        check_enum(f"{where}: visibility", p.get("visibility"), VISIBILITY, True)
        check_enum(f"{where}: ai_assistance", p.get("ai_assistance"), AI)
        check_period(where, p.get("period"), False)
        if p.get("visibility") in ("confidential", "unknown") and not p.get("public_name"):
            W(f"{where}: confidential project without public_name; CV exports will use a generic name")

    names, aliases = {}, {}
    for s in data.get("skills") or []:
        sid = s.get("id")
        where = f"skill {sid}"
        if not s.get("name"):
            E(f"{where}: name is required")
        if not s.get("category"):
            E(f"{where}: category is required")
        check_period(where, s.get("period"))
        f = s.get("factors") or {}
        for k in AGENT_FACTORS:
            v = f.get(k)
            if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 5:
                E(f"{where}: factors.{k} must be an integer 0-5 (got {v!r})")
        check_enum(f"{where}: ai_assistance", s.get("ai_assistance"), AI)
        check_enum(f"{where}: cv", s.get("cv"), CV)
        for t in s.get("tracks") or []:
            if t not in tracks:
                E(f"{where}: unknown track {t!r} (declare it in tracks)")
        evs = s.get("evidence") or []
        if not evs:
            E(f"{where}: needs at least one evidence item")
        for i, ev in enumerate(evs):
            ew = f"{where} evidence[{i}]"
            check_enum(f"{ew}: attribution", ev.get("attribution"), set(ATTRIBUTION), True)
            check_enum(f"{ew}: strength", ev.get("strength"), set(STRENGTH), True)
            if not ev.get("what"):
                E(f"{ew}: 'what' (what was done) is required")
            if ev.get("source_id") is None and ev.get("attribution") != "self-reported":
                E(f"{ew}: source_id is required unless attribution is self-reported")
            elif ev.get("source_id") is not None and ev["source_id"] not in sources:
                E(f"{ew}: unknown source_id {ev['source_id']!r}")
            if ev.get("project_id") is not None and ev["project_id"] not in projects:
                E(f"{ew}: unknown project_id {ev['project_id']!r}")
            if ev.get("strength") == "strong" and not ev.get("refs"):
                W(f"{ew}: strong evidence without refs (paths, SHAs, PR links)")
        key = (s.get("name") or "").lower()
        if key in names:
            W(f"{where}: same name as skill {names[key]}")
        names[key] = sid
        for a in [s.get("name")] + list(s.get("aliases") or []):
            k = (a or "").lower()
            if k in aliases and aliases[k] != sid:
                W(f"{where}: alias {a!r} also used by {aliases[k]}; job matching will be ambiguous")
            aliases.setdefault(k, sid)
        # consistency warnings
        if s.get("period") and isinstance(f.get("sustain"), int):
            span = span_years(s["period"], as_of(data))
            if span is not None:
                if f["sustain"] >= 5 and span < 5 or f["sustain"] == 4 and span < 2 or \
                        f["sustain"] == 3 and span < 1:
                    W(f"{where}: sustain={f['sustain']} but period spans only {span} years")
        attrs = {e.get("attribution") for e in evs}
        if (f.get("depth") or 0) >= 4 and attrs and attrs <= {"manifest-only", "unversioned", "self-reported"}:
            W(f"{where}: depth>=4 rests only on manifest/unversioned/self-reported evidence")
        if "score" in s:
            sc = int(round(100 * sum(weights(data)[k] * min(5, max(0, (f.get(k) or 0))) / 5 for k in WEIGHTS)))
            if sc != s["score"] or s.get("level") != level_of(sc):
                W(f"{where}: computed fields are stale; run `tailor.py score`")
            if s.get("level") == "A" and (s.get("confidence") or 0) < 0.5:
                W(f"{where}: level A with low confidence; find stronger evidence or lower the factors")
        else:
            W(f"{where}: not scored yet; run `tailor.py score`")

    for m in data.get("metrics") or []:
        where = f"metric {m.get('id')}"
        for k in ("label", "value", "source"):
            if m.get(k) in (None, ""):
                E(f"{where}: {k} is required")
        if not isinstance(m.get("verified"), bool):
            E(f"{where}: verified must be true or false")
        check_enum(f"{where}: visibility", m.get("visibility"), VISIBILITY)
        if m.get("project_id") is not None and m["project_id"] not in projects:
            E(f"{where}: unknown project_id {m['project_id']!r}")
    return errors, warnings


# ---------------------------------------------------------------- rendering

def md_escape(s):
    return str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")


def fmt_period(p):
    if not p:
        return ""
    st, en = p.get("start", ""), p.get("end", "")
    st, en = st[:4], ("now" if en == "present" else en[:4])
    return st if st == en else f"{st}-{en}"


def fmt_conf(s):
    c = s.get("confidence")
    return f"{c:.2f}" if isinstance(c, (int, float)) else ""


def skill_title(s):
    return f"{s['name']} ({s['versions']})" if s.get("versions") else s["name"]


def categories(data):
    cats = [(c["id"], c.get("name") or c["id"]) for c in data.get("categories") or []] or list(DEFAULT_CATEGORIES)
    known = {c for c, _ in cats}
    for s in data.get("skills") or []:
        c = s.get("category")
        if c and c not in known:
            cats.append((c, c.replace("-", " ").capitalize()))
            known.add(c)
    return cats


def fit(s):
    return (s.get("score") or 0) * (s.get("confidence") or 0)


def evidence_summary(s, sources, n=2, limit=150, redact=False):
    parts = []
    for e in (s.get("evidence") or [])[:n]:
        src = sources.get(e.get("source_id"), {})
        name = src.get("name")
        if redact and src.get("visibility") in ("confidential", "unknown"):
            name = src.get("public_name") or "confidential"
        parts.append(f"{e.get('what')}" + (f" ({name})" if name else ""))
    text = "; ".join(parts)
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def render(data):
    sources = index(data.get("sources"))
    skills = data.get("skills") or []
    tracks = data.get("tracks") or DEFAULT_TRACKS
    track_names = {t["id"]: t.get("name", t["id"]) for t in tracks}
    subj = data.get("subject") or {}
    counts = {lv: sum(1 for s in skills if s.get("level") == lv) for lv in "ABC"}
    L = [f"# Skills catalog: {subj.get('name', '')}", "",
         f"Generated by tailor-sift from `skills.json` (evidence as of {data.get('as_of')}). "
         "Edit skills.json, not this file, then run `tailor.py score` and `tailor.py render`.", "",
         f"{len(skills)} skills (A {counts['A']}, B {counts['B']}, C {counts['C']}), "
         f"{len(data.get('projects') or [])} projects, {len(data.get('sources') or [])} sources.", "",
         "## Legend", "", "| Column | Meaning |", "|---|---|",
         "| Score | 0-100 proficiency from depth, sustain, volume, ownership, impact and recency (see scoring.md) |",
         "| Lvl | **A** = expert, sustained production use (score 70+). **B** = proficient, shipped in real work "
         "(50-69). **C** = familiar: PoC, brief or small scope (below 50) |",
         "| Conf | How sure the evidence is: **H** high (0.75+), **M** medium (0.50+), **L** low. "
         "Lowered by indirect attribution and heavy AI assistance |",
         "| Src | **W** work, **F** freelance, **O** public open source / personal, **P** private personal, "
         "**U** education |",
         "| CV | **Y** in the CV, **~** implied or partial, **N** missing, blank = not compared |",
         "| ‡ | Built with heavy AI-agent assistance: claim design, specification, review and integration |",
         "| Tracks | " + ", ".join(f"**{t['id']}** {t.get('name', '')}" for t in tracks) + " |", ""]
    cv_code = {"yes": "Y", "partial": "~", "no": "N", "unknown": ""}
    n = 0
    for cid, title in categories(data):
        rows = sorted([s for s in skills if s.get("category") == cid],
                      key=lambda s: (-(s.get("score") or 0), -(s.get("confidence") or 0)))
        if not rows:
            continue
        n += 1
        L += [f"## {n}. {title}", "", "| Skill | Score | Lvl | Conf | Period | Evidence | Src | CV | Tracks |",
              "|---|---|---|---|---|---|---|---|---|"]
        for s in rows:
            mark = " ‡" if s.get("ai_assistance") == "heavy" else ""
            L.append(f"| {md_escape(skill_title(s))}{mark} | {s.get('score', '')} | {s.get('level', '')} | "
                     f"{(s.get('confidence_label') or ' ')[0].upper()} {fmt_conf(s)} | "
                     f"{fmt_period(s.get('period'))} | {md_escape(evidence_summary(s, sources))} | "
                     f"{' '.join(s.get('src') or [])} | {cv_code.get(s.get('cv'), '')} | "
                     f"{' '.join(s.get('tracks') or [])} |")
        L.append("")

    projects = data.get("projects") or []
    skills_by_id = index(skills)
    if projects:
        n += 1
        L += [f"## {n}. Projects", ""]
        for p in projects:
            vis = p.get("visibility", "")
            name = p["name"] + (f" (public name: {p['public_name']})" if p.get("public_name") else "")
            mark = " ‡" if p.get("ai_assistance") == "heavy" else ""
            L += [f"### {name}{mark}", "",
                  f"{fmt_period(p.get('period'))} · {p.get('role', '')} · {vis}"
                  + (f" · evidence {p['strength']}" if p.get("strength") else ""), ""]
            if p.get("summary"):
                L += [p["summary"], ""]
            L += [f"- {h}" for h in p.get("highlights") or []]
            stack = [skills_by_id[k]["name"] for k in p.get("skills") or [] if k in skills_by_id]
            if stack:
                L += [f"- Stack: {', '.join(stack)}"]
            L.append("")

    metrics = data.get("metrics") or []
    if metrics:
        n += 1
        L += [f"## {n}. Quotable metrics", "", "| Metric | Value | As of | Source | Verified |", "|---|---|---|---|---|"]
        for m in metrics:
            L.append(f"| {md_escape(m.get('label'))} | {md_escape(m.get('value'))} | {m.get('as_of', '')} | "
                     f"{md_escape(m.get('source'))} | {'yes' if m.get('verified') else '**no**'} |")
        L.append("")

    n += 1
    L += [f"## {n}. Track quick picks", "", "Top skills per track by score × confidence.", ""]
    for t in tracks:
        rows = sorted([s for s in skills if t["id"] in (s.get("tracks") or [])], key=lambda s: -fit(s))
        if not rows:
            continue
        L.append(f"### {t['id']}: {track_names[t['id']]}")
        L.append("- Skills: " + ", ".join(f"{s['name']} ({s.get('score')}{s.get('level', '')})" for s in rows[:15]))
        ps = [p for p in projects if t["id"] in (p.get("tracks") or [])
              or any(k in {s['id'] for s in rows[:15]} for k in p.get("skills") or [])]
        if ps:
            L.append("- Flagship projects: " + ", ".join(p.get("public_name") or p["name"] for p in ps[:6]))
        L.append("")

    compared = [s for s in skills if s.get("cv") in ("yes", "partial", "no")]
    cvinfo = data.get("cv") or {}
    if compared or cvinfo.get("claims_to_verify"):
        n += 1
        L += [f"## {n}. CV gap analysis", ""]
        if cvinfo.get("path"):
            L += [f"Compared against `{cvinfo['path']}`" + (f" ({cvinfo['compared_at']})" if cvinfo.get(
                "compared_at") else "") + ".", ""]
        missing = sorted([s for s in compared if s["cv"] == "no" and s.get("level") in ("A", "B")],
                         key=lambda s: -fit(s))
        if missing:
            L += ["### Strong evidence missing from the CV", ""]
            L += [f"- {skill_title(s)}: {s.get('level')} {s.get('score')}, {s.get('confidence_label')} confidence"
                  for s in missing] + [""]
        weak = [s for s in compared if s["cv"] in ("yes", "partial")
                and (s.get("level") == "C" or s.get("confidence_label") == "low")]
        if weak:
            L += ["### In the CV but weakly supported", ""]
            L += [f"- {skill_title(s)}: {s.get('level')} {s.get('score')}, {s.get('confidence_label')} confidence"
                  for s in weak] + [""]
        if cvinfo.get("claims_to_verify"):
            L += ["### Claims to verify or reword", ""]
            for c in cvinfo["claims_to_verify"]:
                L.append(f"- \"{c.get('claim')}\": {c.get('finding', '')}"
                         + (f" Suggestion: {c['suggestion']}" if c.get("suggestion") else ""))
            L.append("")

    if data.get("sources"):
        n += 1
        L += [f"## {n}. Sources", "",
              "| Source | Context | Visibility | VCS | Period | Subject commits | AI | Notes |",
              "|---|---|---|---|---|---|---|---|"]
        for s in data["sources"]:
            c = s.get("commits") or {}
            commits = f"{c.get('subject')} / {c.get('total')}" if c.get("total") else (c.get("subject") or "")
            L.append(f"| {md_escape(s.get('name'))} | {s.get('context', '')} | {s.get('visibility', '')} | "
                     f"{s.get('vcs', '')} | {fmt_period(s.get('period'))} | {commits} | "
                     f"{s.get('ai_assistance', '')} | {md_escape(s.get('notes', ''))} |")
        L.append("")
    if data.get("caveats"):
        n += 1
        L += [f"## {n}. Caveats", ""] + [f"- {c}" for c in data["caveats"]] + [""]
    return "\n".join(L)


# ---------------------------------------------------------------- query / export

# Words that are also plain English (or other things): match them only with this exact casing.
CASE_SENSITIVE = {"Express", "REST", "Unity", "Spark", "Bun", "Gin", "Go", "R", "C", "Rails", "Embedded", "Lambda",
                  "Swift", "Rust", "Ruby", "Dart", "Julia", "Elixir", "Scala", "Lua", "Agile", "Claude", "Pulsar",
                  "NATS", "Zephyr", "Unreal", "Bootstrap", "Material UI", "Serverless", "Kanban", "Scrum"}


def term_regex(term, case_sensitive=None):
    term = term.strip()
    if case_sensitive is None:
        case_sensitive = len(term) <= 2 or term in CASE_SENSITIVE
    return re.compile(r"(?<![\w+#./&-])" + re.escape(term) + r"(?![\w+#&]|\.\w)", 0 if case_sensitive else re.I)


def skill_terms(s):
    terms = {s["name"], re.sub(r"\s*\(.*?\)", "", s["name"])}
    terms.update(s.get("aliases") or [])
    return [t for t in terms if t and t.strip()]


def jd_hits(s, jd):
    hits, matched = 0, []
    for t in skill_terms(s):
        n = len(term_regex(t).findall(jd))
        if n:
            hits += n
            matched.append(t)
    return min(hits, 10), sorted(set(matched))


def uncovered_terms(jd, skills):
    """Common technology terms the job mentions that no skill name or alias covers."""
    covered = " | ".join(t for s in skills for t in skill_terms(s))
    out = []
    for t in MULTIWORD_TERMS + TECH_TERMS:
        if t in out or any(term_regex(t).search(m) for m in out):
            continue
        rx = term_regex(t)
        if rx.search(jd) and not term_regex(t, case_sensitive=False).search(covered):
            out.append(t)
    return out


def select(data, args):
    skills = data.get("skills") or []
    out = []
    for s in skills:
        if args.track and not set(args.track) & set(s.get("tracks") or []):
            continue
        if args.category and s.get("category") not in args.category:
            continue
        if (s.get("score") or 0) < args.min_score:
            continue
        if LEVEL_RANK.get(s.get("level"), 0) < LEVEL_RANK.get(args.min_level, 0):
            continue
        if (s.get("confidence") or 0) < args.min_confidence:
            continue
        if args.citable and s.get("visibility") != "public":
            continue
        out.append(s)
    return out


def redact_project(p):
    q = {k: v for k, v in p.items() if k not in ("source_ids",)}
    if p.get("visibility") in ("confidential", "unknown"):
        q["name"] = p.get("public_name") or "Confidential project"
        q.pop("public_name", None)
    return q


def rank(data, args, jd):
    rows = []
    for s in select(data, args):
        hits, matched = jd_hits(s, jd) if jd else (0, [])
        rows.append({"skill": s, "jd_hits": hits, "jd_terms": matched,
                     "rank": fit(s) / 100 + (10 * min(hits, 3) if jd else 0)})
    if jd and args.only_matched:
        rows = [r for r in rows if r["jd_hits"]]
    rows.sort(key=lambda r: (-r["rank"], r["skill"]["name"]))
    if args.top:
        rows = rows[:args.top]
    ids = {r["skill"]["id"]: r for r in rows}
    projects = []
    for p in data.get("projects") or []:
        rel = sum(ids[k]["rank"] for k in p.get("skills") or [] if k in ids)
        if rel > 0:
            projects.append((rel, p))
    projects.sort(key=lambda x: -x[0])
    return rows, [p for _, p in projects]


def cmd_query(data, args):
    jd = ""
    jd_path = getattr(args, "jd", None)
    if jd_path:
        jd = sys.stdin.read() if jd_path == "-" else open(jd_path, encoding="utf-8").read()
    rows, projects = rank(data, args, jd)
    sources = index(data.get("sources"))
    if args.format == "json":
        out = {"subject": (data.get("subject") or {}).get("name"), "as_of": data.get("as_of"),
               "filters": {k: getattr(args, k) for k in ("track", "category", "min_score", "min_level",
                                                         "min_confidence", "citable", "top")},
               "skills": [dict(r["skill"], jd_hits=r["jd_hits"], jd_terms=r["jd_terms"]) for r in rows],
               "projects": [redact_project(p) for p in projects[:10]],
               "metrics": [m for m in data.get("metrics") or []
                           if not args.citable or m.get("visibility", "public") == "public"]}
        if jd:
            out["jd_terms_not_covered"] = uncovered_terms(jd, data.get("skills") or [])
        return json.dumps(out, indent=2, ensure_ascii=False) + "\n"
    if args.format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["id", "name", "category", "score", "level", "confidence", "period", "tracks", "jd_hits",
                    "jd_terms", "evidence"])
        for r in rows:
            s = r["skill"]
            w.writerow([s["id"], skill_title(s), s.get("category"), s.get("score"), s.get("level"),
                        s.get("confidence"), fmt_period(s.get("period")), " ".join(s.get("tracks") or []),
                        r["jd_hits"], "; ".join(r["jd_terms"]), evidence_summary(s, sources, 3, 400, redact=True)])
        return buf.getvalue()
    L = [f"# Skills for this application: {(data.get('subject') or {}).get('name', '')}", ""]
    L += ["| Skill | Score | Lvl | Conf | Period | JD hits | Evidence |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        s = r["skill"]
        L.append(f"| {md_escape(skill_title(s))} | {s.get('score')} | {s.get('level')} | {fmt_conf(s)} | "
                 f"{fmt_period(s.get('period'))} | {r['jd_hits'] or ''} | "
                 f"{md_escape(evidence_summary(s, sources, redact=True))} |")
    if projects:
        L += ["", "## Most relevant projects", ""]
        for p in projects[:6]:
            q = redact_project(p)
            L.append(f"- **{q['name']}** ({fmt_period(p.get('period'))}): {p.get('summary', '')}")
    if jd:
        miss = uncovered_terms(jd, data.get("skills") or [])
        if miss:
            L += ["", "## Job terms with no matching skill", "",
                  "Check whether these are real gaps or missing aliases: " + ", ".join(miss)]
    return "\n".join(L) + "\n"


def cmd_export(data, args):
    rows, projects = rank(data, args, "")
    skills = [r["skill"] for r in rows]
    if args.format == "csv":
        return cmd_query(data, args)
    if args.format == "jsonresume":
        if args.group == "skill":
            out_skills = [{"name": s["name"], "level": LEVEL_LABELS.get(s.get("level"), ""),
                           "keywords": list(s.get("aliases") or [])} for s in skills]
        else:
            out_skills = []
            for cid, title in categories(data):
                ks = [s["name"] for s in sorted(skills, key=lambda s: -fit(s)) if s.get("category") == cid]
                if ks:
                    out_skills.append({"name": title, "keywords": ks})
        names = {s["id"]: s["name"] for s in data.get("skills") or []}
        out_projects = []
        for p in data.get("projects") or []:
            if args.citable and p.get("visibility") != "public":
                continue
            q = redact_project(p)
            per = p.get("period") or {}
            item = {"name": q["name"], "description": p.get("summary", ""),
                    "highlights": p.get("highlights") or [],
                    "keywords": [names[k] for k in p.get("skills") or [] if k in names],
                    "startDate": per.get("start"),
                    "endDate": None if per.get("end") == "present" else per.get("end"),
                    "roles": [p["role"]] if p.get("role") else []}
            if p.get("url") and p.get("visibility") == "public":
                item["url"] = p["url"]
            out_projects.append({k: v for k, v in item.items() if v not in (None, "", [])})
        return json.dumps({"skills": out_skills, "projects": out_projects}, indent=2, ensure_ascii=False) + "\n"
    raise SystemExit(f"unknown format {args.format}")


def cmd_diff(old, new):
    o, n = index(old.get("skills")), index(new.get("skills"))
    L = [f"# Skills diff: {old.get('as_of')} to {new.get('as_of')}", ""]
    added = [n[k] for k in n if k not in o]
    removed = [o[k] for k in o if k not in n]
    if added:
        L += ["## Added", ""] + [f"- {s['name']}: {s.get('score')} {s.get('level')}" for s in added] + [""]
    if removed:
        L += ["## Removed", ""] + [f"- {s['name']}" for s in removed] + [""]
    changed = []
    for k in o.keys() & n.keys():
        a, b = o[k], n[k]
        ds = (b.get("score") or 0) - (a.get("score") or 0)
        dc = (b.get("confidence") or 0) - (a.get("confidence") or 0)
        if abs(ds) >= 3 or a.get("level") != b.get("level") or abs(dc) >= 0.1:
            changed.append((ds, b["name"], f"{a.get('score')}{a.get('level')} -> {b.get('score')}{b.get('level')}, "
                                           f"confidence {a.get('confidence')} -> {b.get('confidence')}"))
    if changed:
        L += ["## Changed", ""] + [f"- {name}: {txt}" for _, name, txt in sorted(changed, key=lambda x: -abs(x[0]))]
    if not (added or removed or changed):
        L.append("No significant changes.")
    return "\n".join(L) + "\n"


def cmd_init(signals, name, out_date):
    sources = []
    for r in (signals.get("repos") or []) + (signals.get("unversioned") or []):
        s = r.get("subject") or {}
        la = r.get("last_author") or {}
        ai = r.get("ai") or {}
        share = ai.get("share") or 0
        guess = "heavy" if share >= 0.5 else "some" if share > 0 or ai.get("config_files") else "none"
        first = s.get("first") or la.get("first") or r.get("modified_first")
        last = s.get("last") or la.get("last") or r.get("modified_last")
        src = {"id": r["id"], "name": r["id"], "context": "unknown", "visibility": "unknown",
               "vcs": r.get("vcs", "none"), "path": r.get("path")}
        if r.get("remote"):
            src["url"] = r["remote"]
        if first and last:
            src["period"] = {"start": first, "end": last}
        if s.get("commits") is not None:
            src["commits"] = {"subject": s["commits"], "total": r.get("commits_total")}
        src["ai_assistance"] = guess
        src["notes"] = ""
        sources.append(src)
    return {
        "schema_version": SCHEMA_VERSION,
        "generator": "tailor-sift",
        "as_of": out_date,
        "subject": {"name": name, "identities": signals.get("authors") or [], "profiles": {}},
        "tracks": DEFAULT_TRACKS,
        "sources": sources,
        "projects": [],
        "skills": [],
        "metrics": [],
        "cv": {},
        "caveats": [],
    }


# ---------------------------------------------------------------- cli

def add_filters(p):
    p.add_argument("--track", action="append", help="keep skills in this track (repeatable)")
    p.add_argument("--category", action="append", help="keep skills in this category (repeatable)")
    p.add_argument("--min-score", type=int, default=0)
    p.add_argument("--min-level", choices=["A", "B", "C"])
    p.add_argument("--min-confidence", type=float, default=0.0)
    p.add_argument("--citable", action="store_true", help="only skills/projects with public evidence")
    p.add_argument("--top", type=int, help="keep the best N skills")
    p.add_argument("--only-matched", action="store_true", help="with --jd: drop skills the job does not mention")
    p.add_argument("-o", "--out", help="output file (default stdout)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="skeleton skills.json from sift.py signals")
    p.add_argument("signals")
    p.add_argument("--name", required=True, help="the subject's name")
    p.add_argument("-o", "--out", default="skills.json")
    p = sub.add_parser("score", help="compute recency, score, level, confidence (in place)")
    p.add_argument("file")
    p = sub.add_parser("validate", help="check structure and consistency")
    p.add_argument("file")
    p.add_argument("--strict", action="store_true", help="fail on warnings too")
    p = sub.add_parser("render", help="write the readable catalog")
    p.add_argument("file")
    p.add_argument("-o", "--out", help="output file (default stdout)")
    p = sub.add_parser("query", help="filter and rank skills, optionally against a job description")
    p.add_argument("file")
    p.add_argument("--jd", help="job description text file, or - for stdin")
    p.add_argument("--format", choices=["md", "json", "csv"], default="md")
    add_filters(p)
    p = sub.add_parser("export", help="export for CV tools")
    p.add_argument("file")
    p.add_argument("--format", choices=["jsonresume", "csv"], default="jsonresume")
    p.add_argument("--group", choices=["category", "skill"], default="category",
                   help="jsonresume: one skills entry per category (default) or per skill")
    add_filters(p)
    p = sub.add_parser("diff", help="compare two catalogs")
    p.add_argument("old")
    p.add_argument("new")
    args = ap.parse_args()

    if args.cmd == "init":
        data = cmd_init(load(args.signals), args.name, datetime.date.today().isoformat())
        save(args.out, data)
        print(f"wrote {args.out} with {len(data['sources'])} sources; fill in context, visibility and names",
              file=sys.stderr)
        return
    if args.cmd == "diff":
        sys.stdout.write(cmd_diff(load(args.old), load(args.new)))
        return
    data = load(args.file)
    if args.cmd == "score":
        errors, _ = validate(data)
        hard = [e for e in errors if "factors." in e or "period" in e]
        if hard:
            print("cannot score:\n  " + "\n  ".join(hard), file=sys.stderr)
            sys.exit(1)
        save(args.file, compute(data))
        errors, warnings = validate(data)
        for msg in errors:
            print(f"error: {msg}", file=sys.stderr)
        for msg in warnings:
            print(f"warning: {msg}", file=sys.stderr)
        sk = data.get("skills") or []
        print(f"scored {len(sk)} skills: " + ", ".join(f"{lv} {sum(1 for s in sk if s['level'] == lv)}"
                                                       for lv in "ABC"), file=sys.stderr)
        sys.exit(1 if errors else 0)
    if args.cmd == "validate":
        errors, warnings = validate(data)
        for msg in errors:
            print(f"error: {msg}")
        for msg in warnings:
            print(f"warning: {msg}")
        print(f"{len(errors)} errors, {len(warnings)} warnings")
        sys.exit(1 if errors or (args.strict and warnings) else 0)
    if args.cmd == "render":
        emit(render(data), args.out)
    elif args.cmd == "query":
        emit(cmd_query(data, args), args.out)
    elif args.cmd == "export":
        emit(cmd_export(data, args), args.out)


if __name__ == "__main__":
    main()
