#!/bin/bash
# audit-tree.sh: a clean checkout for the agent that checks a branch.
# From https://narun.in/notes/ticket-to-pr-agents (MIT licence).
#
#   audit-tree.sh <main> <branch> <new folder>
#   audit-tree.sh origin/main fix-refund ../audit-fix-refund
#
# 1. The branch becomes one commit called "change under review", so its commit messages don't tell the story.
# 2. Files that give agents orders (CLAUDE.md, AGENTS.md, .claude and so on) come from main. A branch
#    doesn't get to instruct its own auditor. If the branch changed any, they're listed for you to read.
#
# Two holes. It doesn't touch code comments, and those can talk a reviewer into things too. And a file your CLAUDE.md
# pulls in with @ still comes from the branch, so look at those yourself.
#
# It's still the same repo underneath: "git log --all" shows the real messages. This stops an honest agent
# from being talked into things. It isn't a sandbox.
set -eu
[ $# = 3 ] || { sed -n '4,16p' "$0"; exit 2; }
main=$1 branch=$2 dir=$3
orders=(CLAUDE.md CLAUDE.local.md AGENTS.md AGENTS.override.md GEMINI.md .claude .codex .gemini .cursor .cursorrules
        .windsurf .windsurfrules .clinerules .mcp.json .github/copilot-instructions.md)

base=$(git merge-base "$main" "$branch")
one=$(git commit-tree "$branch^{tree}" -p "$base" -m "change under review")
git worktree add --quiet --detach "$dir" "$one"

for name in "${orders[@]}"; do
  for spec in ":(top,glob,icase)**/$name" ":(top,glob,icase)**/$name/**"; do
    git -C "$dir" diff --name-only "$base" HEAD -- "$spec"
    # restore also deletes files that exist on the branch and not on main
    git -C "$dir" restore --source="$main" --staged --worktree -- "$spec" 2>/dev/null || true
  done
done | sort -u | sed 's/^/the branch changes agent orders, read this one yourself: /'

echo "ready: $dir   (see the change with: git diff $(git rev-parse --short "$base") HEAD)"
echo "remove it with: git worktree remove --force $dir"
