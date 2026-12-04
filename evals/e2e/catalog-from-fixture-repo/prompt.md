---
description: Builds a catalog end to end from a small fixture repository and checks that it stays calibrated.
tags: [e2e]
runs: 1
max_turns: 80
timeout_seconds: 1800
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit]
---

Map my coding skills from the repositories in ./workspace. I commit as ada@example.com. I have no CV to compare and none of this work is confidential. Write everything to ./out and don't ask me any questions: use sensible defaults for anything else.
