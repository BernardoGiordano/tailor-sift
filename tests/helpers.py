"""Shared paths, script runners and fixture builders for the test suite."""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "tailor-sift"
SCRIPTS = SKILL / "scripts"
EXAMPLE = SKILL / "assets" / "example-skills.json"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
GOLDEN_SCORED = FIXTURES / "example-scored.json"
GOLDEN_RENDER = ROOT / "examples" / "SKILLS.md"

# The developer's own git config never reaches the tests, so signing and hooks stay off.
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def load_script(name):
    """Import scripts/<name>.py as a module."""
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(name, *args, check=True, env=None):
    """Run scripts/<name>.py with the current interpreter."""
    cmd = [sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)]
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if check and proc.returncode != 0:
        raise AssertionError(f"{' '.join(cmd)} exited {proc.returncode}\n{proc.stderr}")
    return proc


def git(repo, *args, env=None):
    proc = subprocess.run(["git", "-c", "commit.gpgsign=false", *args], cwd=repo,
                          env=env or GIT_ENV, capture_output=True, text=True, check=True)
    return proc.stdout


def commit(repo, files, author, email, date, message):
    """Append each text to its file, then commit as the given author on the given day."""
    for path, text in files.items():
        target = Path(repo) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "a", encoding="utf-8") as f:
            f.write(text)
    git(repo, "add", "-A")
    stamp = f"{date}T10:00:00Z"
    env = {**GIT_ENV, "GIT_AUTHOR_NAME": author, "GIT_AUTHOR_EMAIL": email, "GIT_AUTHOR_DATE": stamp,
           "GIT_COMMITTER_NAME": author, "GIT_COMMITTER_EMAIL": email, "GIT_COMMITTER_DATE": stamp}
    git(repo, "commit", "-q", "-m", message, env=env)


def make_workspace(root):
    """Build a workspace with one git repository and one unversioned folder.

    shop/   git: three commits by Ada Rossi, one by Bob Other
    notes/  no version control
    """
    root = Path(root)
    repo = root / "shop"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    ada, ada_email = "Ada Rossi", "ada@example.com"
    commit(repo, {"app/cart.py": "def total(items):\n    return sum(i.price for i in items)\n",
                  "package.json": '{"name": "shop", "dependencies": {"react": "^18.2.0"}}\n'},
           ada, ada_email, "2024-01-10", "Add cart totals")
    commit(repo, {"web/format.ts": "export const fmt = (n: number) => n.toFixed(2);\n"},
           ada, ada_email, "2024-03-05", "Add price formatting")
    commit(repo, {"app/tax.py": "def tax(x):\n    return x * 0.2\n"},
           "Bob Other", "bob@example.com", "2024-04-01", "Add tax")
    commit(repo, {"app/cart.py": "\ndef empty(items):\n    return not items\n"},
           ada, ada_email, "2025-02-11", "Handle empty cart")
    notes = root / "notes"
    notes.mkdir()
    (notes / "readme.txt").write_text("plain notes\n", encoding="utf-8")
    (notes / "script.py").write_text("print(1)\n", encoding="utf-8")
    return root
