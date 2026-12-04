#!/usr/bin/env bash
# Builds ./workspace/shop, a git repository with three commits by Ada Rossi and one by Bob Other.
set -euo pipefail

repo=workspace/shop
mkdir -p "$repo"
cd "$repo"
git init -q

commit() {
  local name=$1 email=$2 day=$3 message=$4
  git add -A
  GIT_AUTHOR_NAME=$name GIT_AUTHOR_EMAIL=$email GIT_AUTHOR_DATE="${day}T10:00:00Z" \
  GIT_COMMITTER_NAME=$name GIT_COMMITTER_EMAIL=$email GIT_COMMITTER_DATE="${day}T10:00:00Z" \
    git -c commit.gpgsign=false commit -q -m "$message"
}

mkdir -p app web
printf 'def total(items):\n    return sum(i.price for i in items)\n' > app/cart.py
printf '{"name": "shop", "dependencies": {"react": "^18.2.0"}}\n' > package.json
commit "Ada Rossi" ada@example.com 2024-01-10 "Add cart totals"

printf 'export const fmt = (n: number) => n.toFixed(2);\n' > web/format.ts
commit "Ada Rossi" ada@example.com 2024-03-05 "Add price formatting"

printf 'def tax(x):\n    return x * 0.2\n' > app/tax.py
commit "Bob Other" bob@example.com 2024-04-01 "Add tax"

printf '\ndef empty(items):\n    return not items\n' >> app/cart.py
commit "Ada Rossi" ada@example.com 2025-02-11 "Handle empty cart"
