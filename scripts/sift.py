#!/usr/bin/env python3
"""
sift.py: collect skill signals from version-controlled folders (git, svn, hg).

    python3 sift.py --list-authors ~/workspace              # who commits where (pick identities)
    python3 sift.py -a ada@example.com -a a.rossi ~/workspace ~/oss
    python3 sift.py -a ada@example.com --svn-scope root --out out ~/work

Writes <out>/signals.json (machine-readable) and <out>/signals.md (summary).
Standard library only. Read-only: it never writes to the repositories.
"""
import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

try:
    import tomllib  # Python 3.11+
except ImportError:  # pragma: no cover
    tomllib = None

VERSION = "1.0"

SKIP_DIRS = {
    "node_modules", "bower_components", "jspm_packages", "vendor", "third_party", "third-party",
    "dist", "build", "target", "out", "bin", "obj", ".gradle", ".idea", ".vscode", "__pycache__",
    ".venv", "venv", "env", "Pods", "DerivedData", ".next", ".nuxt", ".angular", ".svelte-kit",
    "coverage", ".terraform", ".tox", ".mypy_cache", ".pytest_cache", ".cache", "tmp", "temp",
}
VENDORED_RE = re.compile(
    r"(^|/)(node_modules|bower_components|vendor|third_party|third-party|external|deps|dist|build|target|"
    r"generated|gen|Pods|\.yarn)(/|$)", re.I)
GENERATED_RE = re.compile(
    r"(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|bun\.lockb|poetry\.lock|Pipfile\.lock|"
    r"Cargo\.lock|Gemfile\.lock|composer\.lock|go\.sum|gradle\.lockfile|packages\.lock\.json|\.min\.(js|css)|"
    r"\.map|\.pb\.go|_pb2\.py|\.g\.dart|\.designer\.cs)$", re.I)

AI_CONFIG = [
    "CLAUDE.md", "AGENTS.md", "GEMINI.md", ".claude", ".cursor", ".cursorrules", ".windsurfrules",
    ".github/copilot-instructions.md", ".kilocode", ".clinerules", ".aider.conf.yml", ".continue",
    ".codex", ".agents", ".junie", ".amazonq",
]
AI_TOOLS = [
    ("claude", "Claude"), ("anthropic", "Claude"), ("copilot", "GitHub Copilot"), ("codex", "Codex"),
    ("openai", "OpenAI"), ("chatgpt", "ChatGPT"), ("cursor", "Cursor"), ("aider", "Aider"),
    ("gemini", "Gemini"), ("devin", "Devin"), ("jules", "Jules"), ("windsurf", "Windsurf"),
    ("codeium", "Codeium"), ("cline", "Cline"), ("kilo", "Kilo Code"), ("amazon q", "Amazon Q"),
    ("tabnine", "Tabnine"), ("junie", "Junie"),
]
AI_BODY_RE = re.compile(
    r"(generated|created|written|authored|assisted)\s+(with|by|using)\b[^\n]{0,40}?"
    r"(claude|copilot|codex|cursor|aider|chatgpt|gemini|devin|windsurf|kilo|cline|junie)", re.I)
COAUTHOR_RE = re.compile(r"^co-authored-by:\s*(.*?)\s*<([^>]*)>", re.I | re.M)

# extension -> (language, kind). kind: code | markup | style | data | config | doc | build
LANG = {
    ".java": ("Java", "code"), ".kt": ("Kotlin", "code"), ".kts": ("Kotlin", "code"),
    ".scala": ("Scala", "code"), ".groovy": ("Groovy", "code"), ".clj": ("Clojure", "code"),
    ".py": ("Python", "code"), ".pyx": ("Cython", "code"), ".ipynb": ("Jupyter Notebook", "code"),
    ".js": ("JavaScript", "code"), ".mjs": ("JavaScript", "code"), ".cjs": ("JavaScript", "code"),
    ".jsx": ("JavaScript (JSX)", "code"), ".ts": ("TypeScript", "code"), ".mts": ("TypeScript", "code"),
    ".tsx": ("TypeScript (TSX)", "code"), ".vue": ("Vue", "code"), ".svelte": ("Svelte", "code"),
    ".astro": ("Astro", "code"),
    ".c": ("C", "code"), ".h": ("C/C++ header", "code"), ".cpp": ("C++", "code"), ".cc": ("C++", "code"),
    ".cxx": ("C++", "code"), ".hpp": ("C++", "code"), ".hh": ("C++", "code"), ".hxx": ("C++", "code"),
    ".ino": ("Arduino", "code"), ".m": ("Objective-C or MATLAB", "code"), ".mm": ("Objective-C++", "code"),
    ".swift": ("Swift", "code"), ".go": ("Go", "code"), ".rs": ("Rust", "code"), ".zig": ("Zig", "code"),
    ".rb": ("Ruby", "code"), ".php": ("PHP", "code"), ".cs": ("C#", "code"), ".fs": ("F#", "code"),
    ".vb": ("Visual Basic", "code"), ".dart": ("Dart", "code"), ".lua": ("Lua", "code"),
    ".r": ("R", "code"), ".jl": ("Julia", "code"), ".ex": ("Elixir", "code"), ".exs": ("Elixir", "code"),
    ".erl": ("Erlang", "code"), ".hs": ("Haskell", "code"), ".ml": ("OCaml", "code"),
    ".pl": ("Perl or Prolog", "code"), ".pm": ("Perl", "code"), ".nim": ("Nim", "code"),
    ".sh": ("Shell", "code"), ".bash": ("Shell", "code"), ".zsh": ("Shell", "code"),
    ".ps1": ("PowerShell", "code"), ".bat": ("Batch", "code"), ".cmd": ("Batch", "code"),
    ".sql": ("SQL", "code"), ".plsql": ("PL/SQL", "code"),
    ".cls": ("Apex or LaTeX class", "code"), ".trigger": ("Apex", "code"), ".apex": ("Apex", "code"),
    ".s": ("Assembly", "code"), ".asm": ("Assembly", "code"),
    ".glsl": ("GLSL", "code"), ".vert": ("GLSL", "code"), ".frag": ("GLSL", "code"), ".hlsl": ("HLSL", "code"),
    ".metal": ("Metal", "code"), ".cu": ("CUDA", "code"), ".v": ("Verilog or Coq", "code"),
    ".vhd": ("VHDL", "code"), ".sol": ("Solidity", "code"), ".proto": ("Protocol Buffers", "code"),
    ".graphql": ("GraphQL", "code"), ".gql": ("GraphQL", "code"), ".tf": ("Terraform", "code"),
    ".hcl": ("HCL", "config"), ".nix": ("Nix", "code"), ".bicep": ("Bicep", "code"),
    ".html": ("HTML", "markup"), ".htm": ("HTML", "markup"), ".xhtml": ("XHTML / JSF", "markup"),
    ".jsp": ("JSP", "markup"), ".jspf": ("JSP", "markup"), ".ftl": ("FreeMarker", "markup"),
    ".hbs": ("Handlebars", "markup"), ".ejs": ("EJS", "markup"), ".njk": ("Nunjucks", "markup"),
    ".twig": ("Twig", "markup"), ".erb": ("ERB", "markup"), ".razor": ("Razor", "markup"),
    ".cshtml": ("Razor", "markup"), ".xaml": ("XAML", "markup"),
    ".tex": ("LaTeX", "markup"), ".sty": ("LaTeX", "markup"), ".bib": ("BibTeX", "data"),
    ".css": ("CSS", "style"), ".scss": ("SCSS", "style"), ".sass": ("Sass", "style"), ".less": ("Less", "style"),
    ".md": ("Markdown", "doc"), ".mdx": ("MDX", "doc"), ".rst": ("reStructuredText", "doc"),
    ".adoc": ("AsciiDoc", "doc"), ".txt": ("Text", "doc"),
    ".json": ("JSON", "data"), ".yml": ("YAML", "config"), ".yaml": ("YAML", "config"),
    ".toml": ("TOML", "config"), ".xml": ("XML", "config"), ".ini": ("INI", "config"),
    ".properties": ("Java properties", "config"), ".env": ("dotenv", "config"), ".conf": ("Config", "config"),
    ".csv": ("CSV", "data"), ".gradle": ("Gradle", "build"), ".cmake": ("CMake", "build"),
    ".mk": ("Make", "build"),
}
SPECIAL_FILES = {
    "dockerfile": ("Dockerfile", "build"), "makefile": ("Make", "build"), "gnumakefile": ("Make", "build"),
    "cmakelists.txt": ("CMake", "build"), "jenkinsfile": ("Jenkinsfile", "build"),
    "vagrantfile": ("Ruby", "build"), "gemfile": ("Ruby", "build"), "rakefile": ("Ruby", "build"),
    "procfile": ("Procfile", "config"),
}
SKILL_KINDS = {"code", "markup", "style", "build"}

MANIFEST_NAMES = {
    "package.json": "npm", "pom.xml": "maven", "build.gradle": "gradle", "build.gradle.kts": "gradle",
    "settings.gradle": "gradle-settings", "settings.gradle.kts": "gradle-settings",
    "libs.versions.toml": "gradle-catalog", "pyproject.toml": "python", "setup.py": "python-setup",
    "setup.cfg": "python-setup", "pipfile": "pipenv", "go.mod": "go", "cargo.toml": "cargo",
    "gemfile": "bundler", "composer.json": "composer", "packages.config": "nuget",
    "package.swift": "swiftpm", "podfile": "cocoapods", "pubspec.yaml": "pub", "mix.exs": "mix",
    "cmakelists.txt": "cmake", "makefile": "make", "meson.build": "meson", "dockerfile": "docker",
    "docker-compose.yml": "compose", "docker-compose.yaml": "compose", "compose.yml": "compose",
    "compose.yaml": "compose", ".gitlab-ci.yml": "gitlab-ci", "jenkinsfile": "jenkins",
    "azure-pipelines.yml": "azure-pipelines", "bitbucket-pipelines.yml": "bitbucket-pipelines",
    "angular.json": "angular", "nx.json": "nx", "sfdx-project.json": "salesforce-dx",
    "chart.yaml": "helm", "serverless.yml": "serverless", "vercel.json": "vercel",
    "netlify.toml": "netlify", "firebase.json": "firebase", "app.yaml": "app-engine",
    "deno.json": "deno", "androidmanifest.xml": "android", "info.plist": "apple-plist",
    "tsconfig.json": "typescript", "vite.config.ts": "vite", "vite.config.js": "vite",
    "webpack.config.js": "webpack", "requirements.txt": "pip",
}
MAX_DEPS = 400


# ---------------------------------------------------------------- helpers

def run(cmd, cwd=None, timeout=600, env_extra=None):
    """Run a command, return (rc, stdout, stderr). Never raises."""
    env = dict(os.environ)
    env.update({"GIT_TERMINAL_PROMPT": "0", "HGPLAIN": "1", "LC_ALL": "C.UTF-8"})
    if env_extra:
        env.update(env_extra)
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, env=env)
        return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")
    except FileNotFoundError:
        return 127, "", f"{cmd[0]} not installed"
    except subprocess.TimeoutExpired:
        return 124, "", f"timed out after {timeout}s"


def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s or "repo"


def sanitize_url(url):
    if not url:
        return None
    return re.sub(r"(//)[^/@\s]+@", r"\1", url.strip())


def lang_of(path):
    base = path.rsplit("/", 1)[-1].lower()
    if base in SPECIAL_FILES:
        return SPECIAL_FILES[base]
    if base.startswith("dockerfile"):
        return SPECIAL_FILES["dockerfile"]
    _, ext = os.path.splitext(base)
    return LANG.get(ext, (ext or "(none)", "other"))


def is_generated(path):
    return bool(GENERATED_RE.search(path) or VENDORED_RE.search(path))


def dir_of(path, depth=4):
    parts = path.strip("/").split("/")[:-1]
    return "/".join(parts[:depth]) or "."


def month(d):
    return d[:7] if d else None


class Matcher:
    def __init__(self, patterns):
        self.patterns = [p.lower() for p in patterns if p]

    def __call__(self, *fields):
        text = " ".join(f or "" for f in fields).lower()
        return any(p in text for p in self.patterns)


class Stats:
    """Accumulates the subject's footprint for one repository."""

    def __init__(self):
        self.commits = 0
        self.dates = set()
        self.per_year = collections.Counter()
        self.ext = {}  # ext -> dict(commits, files:set, added, deleted)
        self.dirs = collections.Counter()
        self.dir_files = collections.defaultdict(set)
        self.files = collections.Counter()
        self.added = 0
        self.deleted = 0
        self.generated_files = 0
        self.bulk = []
        self.messages = []
        self.empty_messages = 0

    def add_commit(self, date, message):
        self.commits += 1
        if date:
            self.dates.add(date)
            self.per_year[date[:4]] += 1
        first = (message or "").strip().split("\n", 1)[0].strip()
        if first:
            self.messages.append((date, first[:160]))
        else:
            self.empty_messages += 1

    def add_file(self, path, added=None, deleted=None, seen_ext=None):
        if is_generated(path):
            self.generated_files += 1
            return
        base = path.rsplit("/", 1)[-1].lower()
        ext = os.path.splitext(base)[1] or base
        if base in SPECIAL_FILES or base.startswith("dockerfile"):
            ext = base if not base.startswith("dockerfile") else "dockerfile"
        e = self.ext.setdefault(ext, {"commits": 0, "files": set(), "added": 0, "deleted": 0, "sample": path})
        if seen_ext is not None and ext not in seen_ext:
            e["commits"] += 1
            seen_ext.add(ext)
        e["files"].add(path)
        if added is not None:
            e["added"] += added
            e["deleted"] += deleted or 0
            self.added += added
            self.deleted += deleted or 0
        self.files[path] += 1

    def add_dirs(self, paths):
        seen = set()
        for p in paths:
            if is_generated(p):
                continue
            d = dir_of(p)
            self.dir_files[d].add(p)
            if d not in seen:
                self.dirs[d] += 1
                seen.add(d)

    def to_json(self, with_lines, with_commits=True):
        exts = []
        langs = {}
        for ext, e in self.ext.items():
            lang, kind = lang_of(e["sample"])
            row = {"ext": ext, "language": lang, "kind": kind, "commits": e["commits"], "files": len(e["files"])}
            if with_lines:
                row.update(added=e["added"], deleted=e["deleted"])
            exts.append(row)
            if kind in SKILL_KINDS:
                L = langs.setdefault(lang, {"language": lang, "kind": kind, "commits": 0, "files": 0, "added": 0})
                L["commits"] += e["commits"]
                L["files"] += len(e["files"])
                L["added"] += e["added"]
        exts.sort(key=lambda r: (-r["commits"], -r["files"]))
        langs = sorted(langs.values(), key=lambda r: (-r["commits"], -r["files"]))
        if not with_lines:
            for row in langs:
                row.pop("added", None)
        if not with_commits:
            for row in exts + langs:
                row.pop("commits", None)
            langs.sort(key=lambda r: -r["files"])
            exts.sort(key=lambda r: -r["files"])
        dates = sorted(self.dates)
        out = {
            "commits": self.commits,
            "first": dates[0] if dates else None,
            "last": dates[-1] if dates else None,
            "active_days": len(dates),
            "active_months": len({d[:7] for d in dates}),
            "per_year": dict(sorted(self.per_year.items())),
            "languages": langs,
            "extensions": exts[:60],
            "dirs": [{"dir": d, "commits": c, "files": len(self.dir_files[d])} for d, c in self.dirs.most_common(30)],
            "top_files": [{"path": p, "commits": c} for p, c in self.files.most_common(30)],
            "generated_or_vendored_file_changes": self.generated_files,
            "bulk_commits": self.bulk[:25],
            "empty_message_share": round(self.empty_messages / self.commits, 2) if self.commits else None,
            "messages_sample": sample_messages(self.messages, 150),
        }
        if with_lines:
            out["lines"] = {"added": self.added, "deleted": self.deleted}
        return out


def sample_messages(msgs, n):
    """Deduplicated commit subjects spread evenly over time, newest first."""
    seen, uniq = set(), []
    for d, m in sorted(msgs, key=lambda x: x[0] or "", reverse=True):
        k = m.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(f"{d} {m}" if d else m)
    if len(uniq) <= n:
        return uniq
    step = len(uniq) / n
    return [uniq[int(i * step)] for i in range(n)]


# ---------------------------------------------------------------- discovery

def vcs_of(path):
    for name, kind in ((".git", "git"), (".svn", "svn"), (".hg", "hg")):
        if os.path.exists(os.path.join(path, name)):
            return kind
    return None


def discover(root, depth, nested):
    """Return [(path, vcs)] of repositories under root, up to depth levels down."""
    found = []

    def walk(path, level):
        kind = vcs_of(path)
        if kind:
            found.append((path, kind))
            if not nested:
                return
        if level >= depth:
            return
        try:
            entries = sorted(os.scandir(path), key=lambda e: e.name)
        except OSError:
            return
        for e in entries:
            if e.is_dir(follow_symlinks=False) and not e.name.startswith(".") and e.name not in SKIP_DIRS:
                walk(e.path, level + 1)

    walk(root, 0)
    return found


def has_code(path, limit=5000):
    n = 0
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for f in filenames:
            n += 1
            if lang_of(f)[1] in ("code", "markup"):
                return True
            if n > limit:
                return False
    return False


# ---------------------------------------------------------------- manifests

def read_text(path, limit=2_000_000):
    try:
        with open(path, "rb") as f:
            return f.read(limit).decode("utf-8", "replace")
    except OSError:
        return None


def dep(name, version=None, scope=None):
    d = {"name": name}
    if version:
        d["version"] = version
    if scope:
        d["scope"] = scope
    return d


def parse_manifest(kind, path):
    """Return (deps, meta). Best effort, never raises."""
    text = read_text(path)
    if text is None:
        return [], {"error": "unreadable"}
    deps, meta = [], {}
    try:
        if kind == "npm":
            j = json.loads(text)
            for scope in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                for k, v in (j.get(scope) or {}).items():
                    deps.append(dep(k, str(v), None if scope == "dependencies" else scope))
            meta = {k: j[k] for k in ("name", "version", "engines", "type", "workspaces") if k in j}
        elif kind == "maven":
            deps, meta = parse_pom(text)
        elif kind == "gradle":
            for m in re.finditer(r"\b(implementation|api|compile|compileOnly|runtimeOnly|testImplementation|"
                                 r"testRuntimeOnly|annotationProcessor|kapt|ksp|classpath|developmentOnly)"
                                 r"\s*\(?\s*['\"]([^'\"]+)['\"]", text):
                deps.append(dep(m.group(2), scope=m.group(1)))
            for m in re.finditer(r"\b(implementation|api|testImplementation)\s*\(?\s*(libs\.[\w.]+)", text):
                deps.append(dep(m.group(2), scope=m.group(1)))
            for m in re.finditer(r"\bid\s*\(?\s*['\"]([\w.\-]+)['\"]\s*\)?(?:\s*version\s*\(?\s*['\"]([^'\"]+))?", text):
                deps.append(dep(m.group(1), m.group(2), "plugin"))
            for m in re.finditer(r"(sourceCompatibility|targetCompatibility|jvmTarget|languageVersion)\s*[=(]\s*([^\n)]+)", text):
                meta[m.group(1)] = m.group(2).strip()[:40]
        elif kind in ("gradle-catalog", "python", "cargo", "pipenv") and not tomllib:
            meta["note"] = "TOML not parsed: needs Python 3.11+"
        elif kind in ("gradle-catalog", "python", "cargo", "pipenv"):
            t = tomllib.loads(text)
            if kind == "gradle-catalog":
                for k, v in (t.get("libraries") or {}).items():
                    name = v.get("module") or f"{v.get('group')}:{v.get('name')}" if isinstance(v, dict) else str(v)
                    deps.append(dep(name, scope="catalog"))
                meta["versions"] = dict(list((t.get("versions") or {}).items())[:60])
            elif kind == "python":
                proj = t.get("project") or {}
                for s in proj.get("dependencies") or []:
                    deps.append(dep(re.split(r"[\s<>=!~;\[(]", s, maxsplit=1)[0], s))
                for g, items in (proj.get("optional-dependencies") or {}).items():
                    for s in items:
                        deps.append(dep(re.split(r"[\s<>=!~;\[(]", s, maxsplit=1)[0], s, g))
                for g, items in (t.get("dependency-groups") or {}).items():
                    for s in items:
                        if isinstance(s, str):
                            deps.append(dep(re.split(r"[\s<>=!~;\[(]", s, maxsplit=1)[0], s, g))
                poetry = (t.get("tool") or {}).get("poetry") or {}
                for scope in ("dependencies", "dev-dependencies"):
                    for k, v in (poetry.get(scope) or {}).items():
                        deps.append(dep(k, v if isinstance(v, str) else None, scope))
                meta = {k: proj[k] for k in ("name", "requires-python") if k in proj}
                tools = sorted((t.get("tool") or {}).keys())
                if tools:
                    meta["tools"] = tools
            elif kind == "cargo":
                for scope in ("dependencies", "dev-dependencies", "build-dependencies"):
                    for k, v in (t.get(scope) or {}).items():
                        deps.append(dep(k, v if isinstance(v, str) else (v or {}).get("version"), scope))
                pkg = t.get("package") or {}
                meta = {k: pkg[k] for k in ("name", "edition", "rust-version") if k in pkg}
            elif kind == "pipenv":
                for scope in ("packages", "dev-packages"):
                    for k, v in (t.get(scope) or {}).items():
                        deps.append(dep(k, v if isinstance(v, str) else None, scope))
        elif kind == "pip":
            for line in text.splitlines():
                line = line.split("#", 1)[0].strip()
                if line and not line.startswith("-"):
                    name = re.split(r"[\s<>=!~;\[(]", line, maxsplit=1)[0]
                    deps.append(dep(name, line[len(name):].strip() or None))
        elif kind == "python-setup":
            for m in re.finditer(r"['\"]([A-Za-z0-9_.\-]+)\s*([<>=!~][^'\"]*)?['\"]",
                                 " ".join(re.findall(r"install_requires\s*=\s*\[([^\]]*)\]", text, re.S))):
                deps.append(dep(m.group(1), (m.group(2) or "").strip() or None))
        elif kind == "go":
            m = re.search(r"^module\s+(\S+)", text, re.M)
            if m:
                meta["module"] = m.group(1)
            m = re.search(r"^go\s+(\S+)", text, re.M)
            if m:
                meta["go"] = m.group(1)
            block = "\n".join(re.findall(r"require\s*\((.*?)\)", text, re.S)) + "\n" + \
                    "\n".join(re.findall(r"^require\s+([^\s(].*)$", text, re.M))
            for m in re.finditer(r"^\s*(\S+)\s+(v\S+)(\s*//\s*indirect)?", block, re.M):
                deps.append(dep(m.group(1), m.group(2), "indirect" if m.group(3) else None))
        elif kind == "bundler":
            for m in re.finditer(r"^\s*gem\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]+)['\"])?", text, re.M):
                deps.append(dep(m.group(1), m.group(2)))
        elif kind == "composer":
            j = json.loads(text)
            for scope in ("require", "require-dev"):
                for k, v in (j.get(scope) or {}).items():
                    deps.append(dep(k, str(v), None if scope == "require" else scope))
        elif kind == "nuget":
            root = ET.fromstring(text)
            for p in root.iter("package"):
                deps.append(dep(p.get("id"), p.get("version")))
        elif kind == "dotnet":
            root = ET.fromstring(re.sub(r'\sxmlns="[^"]+"', "", text, count=1))
            for p in root.iter("PackageReference"):
                deps.append(dep(p.get("Include") or p.get("Update"), p.get("Version") or p.findtext("Version")))
            for tag in ("TargetFramework", "TargetFrameworks", "TargetFrameworkVersion", "OutputType", "UseWPF",
                        "UseWindowsForms"):
                v = root.findtext(f".//{tag}")
                if v:
                    meta[tag] = v
        elif kind == "swiftpm":
            for m in re.finditer(r"\.package\(\s*(?:name:\s*\"[^\"]+\"\s*,\s*)?url:\s*\"([^\"]+)\"[^)]*?"
                                 r"(?:from:\s*\"([^\"]+)\")?", text):
                deps.append(dep(m.group(1).rstrip("/").rsplit("/", 1)[-1].removesuffix(".git"), m.group(2)))
            m = re.search(r"swift-tools-version:\s*([\d.]+)", text)
            if m:
                meta["swift-tools-version"] = m.group(1)
        elif kind == "cocoapods":
            for m in re.finditer(r"^\s*pod\s+['\"]([^'\"]+)['\"](?:\s*,\s*['\"]([^'\"]+)['\"])?", text, re.M):
                deps.append(dep(m.group(1), m.group(2)))
        elif kind == "pub":
            section = None
            for line in text.splitlines():
                if re.match(r"^(dependencies|dev_dependencies):\s*$", line):
                    section = line.split(":")[0]
                    continue
                if re.match(r"^\S", line):
                    section = None
                    m = re.match(r"^name:\s*(\S+)", line)
                    if m:
                        meta["name"] = m.group(1)
                    continue
                m = re.match(r"^  ([A-Za-z0-9_]+):\s*(\S*)", line)
                if section and m:
                    deps.append(dep(m.group(1), m.group(2) or None,
                                    None if section == "dependencies" else section))
            m = re.search(r"sdk:\s*['\"]?([^'\"\n]+)", text)
            if m:
                meta["sdk"] = m.group(1).strip()
        elif kind == "mix":
            for m in re.finditer(r"\{:(\w+),\s*\"([^\"]+)\"", text):
                deps.append(dep(m.group(1), m.group(2)))
        elif kind == "cmake":
            for m in re.finditer(r"find_package\(\s*(\w+)", text, re.I):
                deps.append(dep(m.group(1), scope="find_package"))
            for m in re.finditer(r"(CMAKE_CXX_STANDARD|CMAKE_C_STANDARD)\s+(\d+)", text):
                meta[m.group(1)] = m.group(2)
            m = re.search(r"project\(\s*([\w\-]+)([^)]*)\)", text, re.I)
            if m:
                meta["project"] = (m.group(1) + m.group(2)).strip()[:80]
        elif kind == "make":
            inc = re.findall(r"^\s*-?include\s+(.+)$", text, re.M)
            if inc:
                meta["includes"] = [i.strip()[:100] for i in inc[:10]]
            m = re.findall(r"^\s*(CFLAGS|CXXFLAGS|LIBS|LDFLAGS)\s*[:+]?=\s*(.+)$", text, re.M)
            if m:
                meta["flags"] = {k: v.strip()[:160] for k, v in m[:8]}
        elif kind == "docker":
            for m in re.finditer(r"^\s*FROM\s+(?:--platform=\S+\s+)?(\S+)", text, re.M | re.I):
                deps.append(dep(m.group(1), scope="base-image"))
        elif kind in ("compose", "gitlab-ci", "bitbucket-pipelines", "azure-pipelines"):
            for m in re.finditer(r"^\s*image:\s*['\"]?([^\s'\"]+)", text, re.M):
                deps.append(dep(m.group(1), scope="image"))
        elif kind == "github-actions":
            for m in re.finditer(r"uses:\s*['\"]?([^\s'\"@]+)(?:@(\S+?))?['\"]?\s*$", text, re.M):
                deps.append(dep(m.group(1), (m.group(2) or "")[:12] or None, "action"))
            meta["runs_on"] = sorted(set(re.findall(r"runs-on:\s*\[?['\"]?([\w.\-]+)", text)))[:6]
        elif kind == "terraform":
            for m in re.finditer(r"^\s*(provider|resource|module|data)\s+\"([\w\-]+)\"", text, re.M):
                deps.append(dep(m.group(2), scope=m.group(1)))
        elif kind == "helm":
            for m in re.finditer(r"-\s*name:\s*(\S+)", text):
                deps.append(dep(m.group(1), scope="chart"))
        elif kind == "salesforce-dx":
            j = json.loads(text)
            meta = {k: j.get(k) for k in ("sourceApiVersion", "namespace") if j.get(k)}
            meta["packages"] = [p.get("package") or p.get("path") for p in j.get("packageDirectories") or []][:20]
        elif kind == "angular":
            j = json.loads(text)
            meta["projects"] = sorted((j.get("projects") or {}).keys())[:30]
    except Exception as ex:  # parsers are best effort
        meta["error"] = f"{type(ex).__name__}: {str(ex)[:120]}"
    seen, uniq = set(), []
    for d in deps:
        if d.get("name") and (d["name"], d.get("scope")) not in seen:
            seen.add((d["name"], d.get("scope")))
            uniq.append(d)
    return uniq[:MAX_DEPS], meta


def parse_pom(text):
    text = re.sub(r'\sxmlns(:\w+)?="[^"]+"', "", text)
    text = re.sub(r"<(/?)\w+:", r"<\1", text)
    root = ET.fromstring(text)
    props = {}
    pr = root.find("properties")
    if pr is not None:
        for p in pr:
            props[p.tag] = (p.text or "").strip()
    for tag in ("groupId", "artifactId", "version"):
        v = root.findtext(tag)
        if v:
            props[f"project.{tag}"] = v.strip()

    def res(v):
        if not v:
            return v
        for _ in range(3):
            v = re.sub(r"\$\{([^}]+)\}", lambda m: props.get(m.group(1), m.group(0)), v)
        return v.strip()

    deps, meta = [], {}
    parent = root.find("parent")
    if parent is not None:
        meta["parent"] = ":".join(filter(None, [parent.findtext("groupId"), parent.findtext("artifactId"),
                                                parent.findtext("version")]))
    for k in ("groupId", "artifactId", "packaging"):
        v = root.findtext(k)
        if v:
            meta[k] = v.strip()
    interesting = {k: v for k, v in props.items()
                   if re.search(r"version|java|release|source|target|encoding", k, re.I)}
    if interesting:
        meta["properties"] = dict(list(interesting.items())[:40])
    modules = [m.text for m in root.findall("modules/module") if m.text]
    if modules:
        meta["modules"] = modules[:60]
    for path, scope_default in (("dependencies/dependency", None),
                                ("dependencyManagement/dependencies/dependency", "managed"),
                                ("build/plugins/plugin", "plugin"),
                                ("build/pluginManagement/plugins/plugin", "plugin")):
        for d in root.findall(path):
            g, a = res(d.findtext("groupId")) or "org.apache.maven.plugins", res(d.findtext("artifactId"))
            deps.append(dep(f"{g}:{a}", res(d.findtext("version")), res(d.findtext("scope")) or scope_default))
    return deps, meta


def manifest_kind(relpath):
    base = relpath.rsplit("/", 1)[-1]
    low = base.lower()
    if relpath.startswith(".github/workflows/") and low.endswith((".yml", ".yaml")):
        return "github-actions"
    if low.endswith((".csproj", ".fsproj", ".vbproj")):
        return "dotnet"
    if low.endswith(".tf"):
        return "terraform"
    if low.endswith(".sln"):
        return "visual-studio"
    if low == "project.pbxproj":
        return "xcode"
    if re.match(r"requirements[\w\-.]*\.txt$", low):
        return "pip"
    if low.startswith("dockerfile") or low.endswith(".dockerfile"):
        return "docker"
    if re.match(r"docker-compose[\w\-.]*\.ya?ml$", low):
        return "compose"
    return MANIFEST_NAMES.get(low)


def scan_manifests(root, relpaths, subject_files):
    out = []
    for rel in relpaths:
        kind = manifest_kind(rel)
        if not kind:
            continue
        if re.search(r"(^|/)(node_modules|bower_components|Pods|\.yarn)/", rel):
            continue
        entry = {"path": rel, "type": kind}
        if VENDORED_RE.search(rel):
            entry["vendored_path"] = True
        if subject_files is not None:
            entry["touched_by_subject"] = subject_files.get(rel, 0)
        full = os.path.join(root, rel)
        if os.path.isfile(full) and kind not in ("visual-studio", "xcode", "jenkins", "typescript", "vite",
                                                 "webpack", "nx", "vercel", "firebase", "app-engine", "deno",
                                                 "android", "apple-plist", "serverless", "meson",
                                                 "gradle-settings"):
            deps, meta = parse_manifest(kind, full)
            if deps:
                entry["deps"] = deps
            if meta:
                entry["meta"] = meta
        out.append(entry)
        if len(out) >= 250:
            break
    return out


def ai_config(root, relpaths=None):
    found = []
    for name in AI_CONFIG:
        if os.path.exists(os.path.join(root, name)):
            found.append(name)
    if relpaths:
        nested = sorted({p for p in relpaths if p.rsplit("/", 1)[-1] in ("CLAUDE.md", "AGENTS.md", "GEMINI.md")
                         and "/" in p})
        found += nested[:10]
    return found


def tree_languages(relpaths):
    c = collections.Counter()
    for p in relpaths:
        if is_generated(p):
            continue
        lang, kind = lang_of(p)
        if kind in SKILL_KINDS:
            c[lang] += 1
    return [{"language": k, "files": v} for k, v in c.most_common(20)]


def ai_tools_in(text):
    low = (text or "").lower()
    return sorted({label for key, label in AI_TOOLS if key in low})


# ---------------------------------------------------------------- git

def git_repo(path, match, args):
    rc, top, err = run(["git", "-C", path, "rev-parse", "--show-toplevel"])
    if rc != 0:
        return None, f"{path}: not a usable git repository ({err.strip()[:200]})"
    root = top.strip()
    g = ["git", "-c", "core.quotepath=off", "-c", "core.fsmonitor=false", "-C", root]
    info = {"vcs": "git", "path": root}
    rc, remote, _ = run(g + ["remote", "get-url", "origin"])
    info["remote"] = sanitize_url(remote) if rc == 0 else None
    rc, branch, _ = run(g + ["rev-parse", "--abbrev-ref", "HEAD"])
    info["branch"] = branch.strip() if rc == 0 else None

    log_cmd = g + ["log", "--exclude=refs/stash", "--exclude=refs/notes/*", "--all", "--no-merges", "--date=short",
                   "--numstat", "--format=%x1e%H%x1f%aN%x1f%aE%x1f%ad%x1f%B%x1f"]
    if args.since:
        log_cmd.append(f"--since={args.since}")
    rc, out, err = run(log_cmd, timeout=args.timeout)
    if rc != 0:
        if "does not have any commits" in err or "bad default revision" in err or not out:
            out = ""
        else:
            return None, f"{root}: git log failed ({err.strip()[:200]})"

    st = Stats()
    authors = collections.Counter()
    total = 0
    coauthored = 0
    ai_commits = collections.Counter()
    ai_total = 0
    subject_files = collections.Counter()
    all_dates = []
    for rec in out.split("\x1e"):
        if not rec.strip():
            continue
        parts = rec.split("\x1f")
        if len(parts) < 6:
            continue
        sha, name, email, date, body, numstat = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5]
        total += 1
        all_dates.append(date)
        authors[(name, email)] += 1
        coauthors = COAUTHOR_RE.findall(body)
        is_author = match(name, email)
        is_coauthor = not is_author and any(match(n, e) for n, e in coauthors)
        if not (is_author or is_coauthor):
            continue
        if is_coauthor:
            coauthored += 1
        tools = set()
        for n, e in coauthors:
            tools.update(ai_tools_in(n + " " + e))
        m = AI_BODY_RE.search(body)
        if m:
            tools.update(ai_tools_in(m.group(0)))
        if tools:
            ai_total += 1
            for t in tools:
                ai_commits[t] += 1
        rows = []
        for line in numstat.strip("\n").split("\n"):
            if not line.strip():
                continue
            cols = line.split("\t")
            if len(cols) != 3:
                continue
            a, d, p = cols
            p = re.sub(r"\{[^{}]*? => ([^{}]*)\}", r"\1", p)
            if " => " in p:
                p = p.split(" => ", 1)[1]
            p = p.replace("//", "/")
            rows.append((int(a) if a.isdigit() else 0, int(d) if d.isdigit() else 0, p))
        added = sum(r[0] for r in rows)
        st.add_commit(date, body)
        if len(rows) > args.bulk_files or added > args.bulk_lines:
            st.bulk.append({"sha": sha[:10], "date": date, "files": len(rows), "added": added,
                            "subject": body.strip().split("\n", 1)[0][:120]})
            continue
        seen_ext = set()
        for a, d, p in rows:
            st.add_file(p, a, d, seen_ext)
            subject_files[p] += 1
        st.add_dirs([r[2] for r in rows])

    rc, files_out, _ = run(g + ["ls-files"], timeout=args.timeout)
    relpaths = files_out.splitlines() if rc == 0 else []
    rc, tags_out, _ = run(g + ["for-each-ref", "refs/tags",
                               "--format=%(taggername)%1f%(taggeremail)%1f%(authorname)%1f%(authoremail)"])
    tags_total = tags_subject = 0
    for line in tags_out.splitlines():
        f = line.split("\x1f")
        if len(f) == 4:
            tags_total += 1
            if match(f[0] or f[2], f[1] or f[3]):
                tags_subject += 1

    info.update({
        "commits_total": total,
        "contributors": len({a[1].lower() for a in authors}),
        "repo_first": min(all_dates) if all_dates else None,
        "repo_last": max(all_dates) if all_dates else None,
        "top_authors": [{"name": n, "commits": c, "is_subject": match(n, e)}
                        for (n, e), c in authors.most_common(8)],
        "subject": st.to_json(with_lines=True),
        "subject_coauthored_commits": coauthored,
        "tags": {"total": tags_total, "by_subject": tags_subject},
        "tree": {"tracked_files": len(relpaths), "languages": tree_languages(relpaths)},
        "manifests": scan_manifests(root, relpaths, subject_files),
        "ai": {"config_files": ai_config(root, relpaths), "subject_commits_with_ai_markers": ai_total,
               "tools": dict(ai_commits)},
    })
    s = info["subject"]["commits"]
    info["share"] = round(s / total, 3) if total else None
    info["ai"]["share"] = round(ai_total / s, 3) if s else None
    return info, None


def git_authors(path):
    rc, out, _ = run(["git", "-C", path, "log", "--all", "--format=%aN\x1f%aE"])
    c = collections.Counter()
    for line in out.splitlines():
        if "\x1f" in line:
            n, e = line.split("\x1f", 1)
            c[f"{n} <{e}>"] += 1
    return c


# ---------------------------------------------------------------- svn

def svn_info(path):
    rc, out, err = run(["svn", "info", "--xml", "--non-interactive", path], timeout=60)
    if rc != 0:
        return None, err.strip()[:200]
    e = ET.fromstring(out).find("entry")
    return {
        "url": e.findtext("url"),
        "root_url": e.findtext("repository/root"),
        "uuid": e.findtext("repository/uuid"),
        "wc_root": e.findtext("wc-info/wcroot-abspath") or path,
        "revision": e.get("revision"),
    }, None


def svn_last_authors(wc, match, timeout):
    """Offline: last-changed author of every file in the working copy."""
    rc, out, err = run(["svn", "info", "-R", "--xml", "--non-interactive", wc], timeout=timeout)
    if rc != 0:
        return None, err.strip()[:200]
    root = ET.fromstring(out)
    st = Stats()
    counts = collections.Counter()
    relpaths = []
    wc_abs = os.path.abspath(wc)
    for e in root.iter("entry"):
        if e.get("kind") != "file":
            continue
        rel = os.path.relpath(os.path.abspath(e.get("path")), wc_abs).replace(os.sep, "/")
        relpaths.append(rel)
        author = e.findtext("commit/author") or ""
        counts[author] += 1
        if match(author):
            date = (e.findtext("commit/date") or "")[:10]
            if date:
                st.dates.add(date)
            st.add_file(rel)
            st.add_dirs([rel])
    j = st.to_json(with_lines=False, with_commits=False)
    j["dirs"] = [{"dir": d["dir"], "files": d["files"]} for d in j["dirs"]]
    keep = {k: j[k] for k in ("languages", "extensions", "dirs", "first", "last")}
    keep["files"] = sum(c for a, c in counts.items() if match(a))
    keep["files_total"] = len(relpaths)
    keep["note"] = "first/last are last-change dates of files whose last author is the subject"
    return {"last_author": keep, "relpaths": relpaths, "authors": counts}, None


def svn_project(path):
    parts = [p for p in path.strip("/").split("/") if p]
    if not parts:
        return "/"
    if parts[0] in ("branches", "tags") and len(parts) > 1:
        return "/".join(parts[:2])
    if parts[0] == "trunk":
        return "trunk"
    if len(parts) > 2 and parts[1] in ("branches", "tags"):
        return "/".join(parts[:3])
    if len(parts) > 1 and parts[1] == "trunk":
        return f"{parts[0]}/trunk"
    return parts[0]


def svn_log(target, match, args):
    cmd = ["svn", "log", "--xml", "-v", "--non-interactive", target]
    if args.since:
        cmd[3:3] = ["-r", f"{{{args.since}}}:HEAD"]
    rc, out, err = run(cmd, timeout=args.timeout)
    if rc != 0:
        return None, err.strip()[:300]
    root = ET.fromstring(out)
    st = Stats()
    total = 0
    authors = collections.Counter()
    projects = {}
    all_dates = []
    for e in root.iter("logentry"):
        total += 1
        author = e.findtext("author") or ""
        date = (e.findtext("date") or "")[:10]
        all_dates.append(date)
        authors[author] += 1
        if not match(author):
            continue
        paths = [(p.text or "", p.get("kind") or "", p.get("copyfrom-path")) for p in e.iter("path")]
        msg = e.findtext("msg") or ""
        if paths and all(cf for _, _, cf in paths):
            continue  # pure branch/tag copy, not code work
        st.add_commit(date, msg)
        for proj in {svn_project(p) for p, _, _ in paths}:
            pr = projects.setdefault(proj, {"project": proj, "commits": 0, "first": date, "last": date, "paths": set()})
            pr["commits"] += 1
            pr["first"] = min(pr["first"], date)
            pr["last"] = max(pr["last"], date)
        files = [p for p, kind, _ in paths if kind == "file" or (not kind and os.path.splitext(p)[1])]
        for proj_path in files:
            projects[svn_project(proj_path)]["paths"].add(proj_path)
        if len(files) > args.bulk_files:
            st.bulk.append({"rev": e.get("revision"), "date": date, "files": len(files),
                            "subject": msg.strip().split("\n", 1)[0][:120]})
            continue
        seen_ext = set()
        for p in files:
            st.add_file(p, seen_ext=seen_ext)
        st.add_dirs(files)
    proj_rows = sorted(projects.values(), key=lambda r: -r["commits"])
    for r in proj_rows:
        r["paths_touched"] = len(r.pop("paths"))
    return {
        "commits_total": total,
        "contributors": len(authors),
        "repo_first": min(all_dates) if all_dates else None,
        "repo_last": max(all_dates) if all_dates else None,
        "top_authors": [{"name": a, "commits": c, "is_subject": match(a)} for a, c in authors.most_common(8)],
        "subject": st.to_json(with_lines=False),
        "svn_projects": proj_rows[:60],
    }, None


def svn_repo(path, match, args, root_logs):
    info, err = svn_info(path)
    if not info:
        return None, f"{path}: svn info failed ({err})"
    wc = info["wc_root"]
    out = {"vcs": "svn", "path": wc, "remote": sanitize_url(info["url"]),
           "root_url": sanitize_url(info["root_url"]), "notes": []}
    la, err = svn_last_authors(wc, match, args.timeout)
    relpaths = []
    if la:
        out["last_author"] = la["last_author"]
        relpaths = la["relpaths"]
    else:
        out["notes"].append(f"svn info -R failed: {err}")
    if args.svn_offline:
        out["notes"].append("offline mode: no svn log; evidence is last-author only")
    else:
        target = info["root_url"] if args.svn_scope == "root" else info["url"]
        key = target
        if args.svn_scope == "root" and key in root_logs:
            out["notes"].append(f"log for {sanitize_url(target)} reported under {root_logs[key]}")
        else:
            log, err = svn_log(target, match, args)
            if log:
                out.update(log)
                out["log_scope"] = args.svn_scope
                root_logs[key] = wc
            else:
                out["notes"].append(f"svn log failed ({err}); evidence is last-author only")
    out["tree"] = {"tracked_files": len(relpaths), "languages": tree_languages(relpaths)}
    out["manifests"] = scan_manifests(wc, relpaths, None)
    out["ai"] = {"config_files": ai_config(wc, relpaths)}
    s = (out.get("subject") or {}).get("commits")
    if s is not None and out.get("commits_total"):
        out["share"] = round(s / out["commits_total"], 3)
    return out, None


def svn_authors(path):
    info, _ = svn_info(path)
    if not info:
        return collections.Counter()
    rc, out, _ = run(["svn", "log", "--xml", "-q", "--non-interactive", info["url"]], timeout=600)
    c = collections.Counter()
    if rc == 0:
        for e in ET.fromstring(out).iter("logentry"):
            c[e.findtext("author") or "(none)"] += 1
    return c


# ---------------------------------------------------------------- hg

HG_TEMPLATE = "\\x1e{node|short}\\x1f{author}\\x1f{date|shortdate}\\x1f{desc}\\x1f{join(files, '\\x1d')}"


def hg_repo(path, match, args):
    h = ["hg", "--repository", path, "--noninteractive"]
    cmd = h + ["log", "--template", HG_TEMPLATE]
    if args.since:
        cmd += ["--date", f">{args.since}"]
    rc, out, err = run(cmd, timeout=args.timeout)
    if rc != 0:
        return None, f"{path}: hg log failed ({err.strip()[:200]})"
    info = {"vcs": "hg", "path": path}
    rc, remote, _ = run(h + ["paths", "default"])
    info["remote"] = sanitize_url(remote) if rc == 0 else None
    st = Stats()
    authors = collections.Counter()
    total = 0
    all_dates = []
    for rec in out.split("\x1e"):
        parts = rec.split("\x1f")
        if len(parts) < 5:
            continue
        node, author, date, desc, files = parts[:5]
        total += 1
        all_dates.append(date)
        authors[author] += 1
        if not match(author):
            continue
        st.add_commit(date, desc)
        flist = [f for f in files.split("\x1d") if f]
        if len(flist) > args.bulk_files:
            st.bulk.append({"sha": node, "date": date, "files": len(flist), "subject": desc.split("\n", 1)[0][:120]})
            continue
        seen = set()
        for f in flist:
            st.add_file(f, seen_ext=seen)
        st.add_dirs(flist)
    rc, files_out, _ = run(h + ["files"], cwd=path, timeout=args.timeout)
    relpaths = [p.replace(os.sep, "/") for p in files_out.splitlines()] if rc == 0 else []
    info.update({
        "commits_total": total,
        "contributors": len(authors),
        "repo_first": min(all_dates) if all_dates else None,
        "repo_last": max(all_dates) if all_dates else None,
        "top_authors": [{"name": a.split("<")[0].strip(), "commits": c, "is_subject": match(a)}
                        for a, c in authors.most_common(8)],
        "subject": st.to_json(with_lines=False),
        "tree": {"tracked_files": len(relpaths), "languages": tree_languages(relpaths)},
        "manifests": scan_manifests(path, relpaths, None),
        "ai": {"config_files": ai_config(path, relpaths)},
    })
    s = info["subject"]["commits"]
    info["share"] = round(s / total, 3) if total else None
    return info, None


def hg_authors(path):
    rc, out, _ = run(["hg", "--repository", path, "log", "--template", "{author}\\n"])
    return collections.Counter(out.splitlines())


# ---------------------------------------------------------------- unversioned

def unversioned(path):
    st = Stats()
    relpaths, mtimes = [], []
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for f in filenames:
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, path).replace(os.sep, "/")
            relpaths.append(rel)
            try:
                mtimes.append(os.path.getmtime(full))
            except OSError:
                pass
            if len(relpaths) >= 20000:
                break
        if len(relpaths) >= 20000:
            break
    for rel in relpaths:
        st.add_file(rel)
        st.add_dirs([rel])
    j = st.to_json(with_lines=False, with_commits=False)
    j["dirs"] = [{"dir": d["dir"], "files": d["files"]} for d in j["dirs"]]
    fmt = lambda t: datetime.date.fromtimestamp(t).isoformat()  # noqa: E731
    return {
        "vcs": "none",
        "path": path,
        "files": len(relpaths),
        "modified_first": fmt(min(mtimes)) if mtimes else None,
        "modified_last": fmt(max(mtimes)) if mtimes else None,
        "languages": j["languages"],
        "dirs": j["dirs"][:15],
        "manifests": scan_manifests(path, relpaths, None),
        "ai": {"config_files": ai_config(path, relpaths)},
        "note": "no version control: authorship cannot be proven; file dates are modification times",
    }


# ---------------------------------------------------------------- report

def merge_totals(repos):
    per_year = collections.Counter()
    langs = {}
    total = 0
    for r in repos:
        s = r.get("subject") or {}
        total += s.get("commits") or 0
        per_year.update(s.get("per_year") or {})
        src = s.get("languages") or (r.get("last_author") or {}).get("languages") or []
        for L in src:
            row = langs.setdefault(L["language"], {"language": L["language"], "commits": 0, "files": 0,
                                                   "added": 0, "repos": 0})
            row["commits"] += L.get("commits") or 0
            row["files"] += L.get("files") or 0
            row["added"] += L.get("added") or 0
            row["repos"] += 1
    return {
        "subject_commits": total,
        "repos_with_subject_activity": sum(1 for r in repos if (r.get("subject") or {}).get("commits")
                                           or (r.get("last_author") or {}).get("files")),
        "per_year": dict(sorted(per_year.items())),
        "languages": sorted(langs.values(), key=lambda r: (-r["commits"], -r["files"])),
    }


def top_langs(r, n=4):
    s = r.get("subject") or {}
    src = s.get("languages") or (r.get("last_author") or {}).get("languages") or r.get("languages") or []
    return ", ".join(L["language"] for L in src[:n])


def markdown(report):
    L = [f"# Signals: {', '.join(report['authors'])}", "",
         f"Generated {report['generated_at']} by tailor-sift `sift.py` {VERSION}. Raw data: `signals.json`.", ""]
    t = report["totals"]
    L += [f"- Subject commits: **{t['subject_commits']}** across {t['repos_with_subject_activity']} of "
          f"{len(report['repos'])} repositories", ""]
    L += ["## Repositories", "",
          "| Source id | VCS | Subject commits | Share | Period | Active days | Top languages | AI | Flags |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(report["repos"], key=lambda r: -((r.get("subject") or {}).get("commits") or 0)):
        s = r.get("subject") or {}
        la = r.get("last_author") or {}
        commits = s.get("commits")
        commits_txt = f"{commits} / {r.get('commits_total')}" if commits is not None else \
            f"last author of {la.get('files', 0)} files"
        share = f"{round(100 * r['share'])}%" if r.get("share") is not None else ""
        period = f"{s.get('first') or la.get('first') or ''} to {s.get('last') or la.get('last') or ''}"
        ai = r.get("ai") or {}
        ai_txt = ", ".join(filter(None, [
            f"{ai.get('subject_commits_with_ai_markers')} marked" if ai.get("subject_commits_with_ai_markers") else "",
            "config" if ai.get("config_files") else ""]))
        flags = []
        if s.get("bulk_commits"):
            flags.append(f"{len(s['bulk_commits'])} bulk")
        if (s.get("empty_message_share") or 0) > 0.5:
            flags.append(f"{round(100 * s['empty_message_share'])}% empty msgs")
        if r.get("subject_coauthored_commits"):
            flags.append(f"{r['subject_coauthored_commits']} co-authored")
        flags += [n[:60] for n in r.get("notes") or []]
        L.append(f"| {r['id']} | {r['vcs']} | {commits_txt} | {share} | {period} | {s.get('active_days', '')} | "
                 f"{top_langs(r)} | {ai_txt} | {'; '.join(flags)} |")
    if report["unversioned"]:
        L += ["", "## Unversioned folders (authorship unproven)", "",
              "| Source id | Files | Modified | Top languages | Manifests |", "|---|---|---|---|---|"]
        for u in report["unversioned"]:
            L.append(f"| {u['id']} | {u['files']} | {u['modified_first']} to {u['modified_last']} | {top_langs(u)} | "
                     f"{', '.join(sorted({m['type'] for m in u['manifests']}))} |")
    L += ["", "## Languages (subject footprint)", "", "| Language | Commits touching | Files | Lines added | Repos |",
          "|---|---|---|---|---|"]
    for row in t["languages"][:30]:
        L.append(f"| {row['language']} | {row['commits']} | {row['files']} | {row['added'] or ''} | {row['repos']} |")
    L += ["", "## Commits per year", "", "| Year | Commits |", "|---|---|"]
    L += [f"| {y} | {c} |" for y, c in t["per_year"].items()]
    if report["errors"]:
        L += ["", "## Errors", ""] + [f"- {e}" for e in report["errors"]]
    L += ["", "Next: read the code behind these numbers (see references/method.md), then write skills.json.", ""]
    return "\n".join(L)


def list_authors(paths, depth, nested):
    total = collections.Counter()
    repos = collections.defaultdict(set)
    for root in paths:
        for path, kind in discover(os.path.abspath(os.path.expanduser(root)), depth, nested):
            c = {"git": git_authors, "svn": svn_authors, "hg": hg_authors}[kind](path)
            total.update(c)
            for a in c:
                repos[a].add(os.path.basename(path))
    print(f"{'commits':>8}  {'repos':>5}  identity")
    for a, n in total.most_common(200):
        print(f"{n:>8}  {len(repos[a]):>5}  {a}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="repositories or folders containing repositories")
    ap.add_argument("-a", "--author", action="append", default=[],
                    help="identity to attribute: email, name or svn username (case-insensitive substring); repeat")
    ap.add_argument("--list-authors", action="store_true", help="list commit identities and exit")
    ap.add_argument("--out", default="tailor-sift-out", help="output folder (default: tailor-sift-out)")
    ap.add_argument("--depth", type=int, default=4, help="how deep to look for repositories (default 4)")
    ap.add_argument("--nested", action="store_true", help="also look for repositories inside repositories")
    ap.add_argument("--since", help="only commits after this date (YYYY-MM-DD)")
    ap.add_argument("--svn-scope", choices=["wc", "root"], default="wc",
                    help="svn log of the checked-out path (wc) or of the whole repository root (root)")
    ap.add_argument("--svn-offline", action="store_true", help="skip svn log; use last-author data only")
    ap.add_argument("--no-unversioned", action="store_true", help="skip folders without version control")
    ap.add_argument("--bulk-files", type=int, default=300, help="commits touching more files are 'bulk'")
    ap.add_argument("--bulk-lines", type=int, default=20000, help="commits adding more lines are 'bulk'")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per VCS command (default 900)")
    args = ap.parse_args()

    if args.list_authors:
        list_authors(args.paths, args.depth, args.nested)
        return
    if not args.author:
        ap.error("pass at least one --author (use --list-authors to find them)")
    match = Matcher(args.author)

    repos, unv, errors = [], [], []
    ids = collections.Counter()
    root_logs = {}

    def new_id(name):
        base = slug(name)
        ids[base] += 1
        return base if ids[base] == 1 else f"{base}-{ids[base]}"

    for raw in args.paths:
        root = os.path.abspath(os.path.expanduser(raw))
        if not os.path.isdir(root):
            errors.append(f"{raw}: not a folder")
            continue
        found = discover(root, args.depth, args.nested)
        for path, kind in found:
            print(f"sifting {kind:3} {path}", file=sys.stderr)
            if kind == "git":
                info, err = git_repo(path, match, args)
            elif kind == "svn":
                info, err = svn_repo(path, match, args, root_logs)
            else:
                info, err = hg_repo(path, match, args)
            if err:
                errors.append(err)
            if info:
                info = {"id": new_id(os.path.basename(info["path"].rstrip("/"))), **info}
                repos.append(info)
        if args.no_unversioned:
            continue
        repo_paths = [p for p, _ in found]
        if not found:
            candidates = [root]
        elif root in repo_paths:
            candidates = []
        else:
            candidates = [e.path for e in sorted(os.scandir(root), key=lambda e: e.name)
                          if e.is_dir(follow_symlinks=False) and not e.name.startswith(".")
                          and e.name not in SKIP_DIRS]
        for c in candidates:
            if any(p == c or p.startswith(c + os.sep) or c.startswith(p + os.sep) for p in repo_paths):
                continue
            if has_code(c):
                print(f"sifting --- {c} (unversioned)", file=sys.stderr)
                u = unversioned(c)
                unv.append({"id": new_id(os.path.basename(c)), **u})

    report = {
        "tool": "tailor-sift/sift.py",
        "version": VERSION,
        "generated_at": datetime.date.today().isoformat(),
        "authors": args.author,
        "options": {k: getattr(args, k) for k in ("since", "svn_scope", "svn_offline", "bulk_files", "bulk_lines")},
        "totals": merge_totals(repos),
        "repos": repos,
        "unversioned": unv,
        "errors": errors,
    }
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "signals.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    with open(os.path.join(args.out, "signals.md"), "w", encoding="utf-8") as f:
        f.write(markdown(report))
    print(f"wrote {os.path.join(args.out, 'signals.json')} and signals.md "
          f"({len(repos)} repos, {len(unv)} unversioned, {len(errors)} errors)", file=sys.stderr)


if __name__ == "__main__":
    main()
