# Evals

Behavior tests for the skill, run with [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals). Every run is a real agent session billed to your account, so run them before a release or after changing `SKILL.md`, not on every push.

| Suite | Tag | What it checks | Cost |
|---|---|---|---|
| `triggers/` | `trigger` | The skill fires on requests it should handle and stays quiet on near-misses | Low: read-only tools, 6 turns per run |
| `e2e/` | `e2e` | A catalog built from a fixture repository: scripts run, files exist, Python is found, nothing is rated A | High: up to 80 turns with Bash |

## Run

From the repository root:

```bash
# triggering, 3 runs per case with a no-plugin baseline
claude plugin eval . --tag trigger --max-cost-usd 5

# end to end, one arm; the scaffold builds the fixture repository
claude plugin eval . --tag e2e --scaffold --ablation none --max-cost-usd 10 --allow-tools Bash Write Edit
```

To iterate on one case, add `--case <name> --runs 1 --ablation none`. Reports land in `evals/results/`, which git ignores.

## Add a case

Each case is a folder with a `prompt.md` (run limits in frontmatter, the user's request as the body) and one grader per file under `graders/`. Phrase prompts the way a user would, without naming the skill. Prefer free graders (`tool_used`, `regex`, `file_exists`) and keep `llm` graders for short, concrete PASS and FAIL rubrics.
