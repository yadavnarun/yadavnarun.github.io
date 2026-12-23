#!/bin/bash
# red-green.sh: a new test has to fail without the fix and pass with it.
# From https://narun.in/notes/ticket-to-pr-agents (MIT licence).
#
#   red-green.sh <base> "<test command>" <test file>...
#   red-green.sh main "pytest -q" tests/test_refund.py
#
# It takes the commit your branch started from, copies only the test files onto it, and runs them there.
# Then it runs them on your branch. Exit 0: red then green. Exit 1: the test proves nothing. Exit 2: couldn't check.
#
# "Red" means exit code 1. pytest uses 2 to 5 when nothing ran (a bad import at the top, no tests found). It also
# uses 1 for a missing fixture, so an ERROR line counts as "couldn't check". A 1 still doesn't say WHY the test failed,
# so the failure is printed for you to read: an ImportError inside the test, or one red test next to four that
# always pass, look the same from here. Other runners: RED="1 2" red-green.sh ...
set -u
[ $# -ge 3 ] || { sed -n '4,14p' "$0"; exit 2; }
base=$1 run=$2; shift 2
RED=${RED:-1}

cd "$(git rev-parse --show-toplevel)" || exit 2
start=$(git merge-base "$base" HEAD) || exit 2
if ! git diff --quiet HEAD; then echo "commit your changes first, this checks commits"; exit 2; fi

tmp=$(mktemp -d)
trap 'git worktree remove --force "$tmp/old" >/dev/null 2>&1; rm -rf "$tmp"' EXIT
git worktree add --quiet --detach "$tmp/old" "$start" || exit 2
for file in "$@"; do
  mkdir -p "$tmp/old/$(dirname "$file")"
  git show "HEAD:$file" > "$tmp/old/$file" || { echo "$file isn't committed"; exit 2; }
done

# PYTHONPATH first, or a package installed with "pip install -e" loads the branch's code in both runs.
try() { (cd "$1" && shift && PYTHONPATH="$PWD:$PWD/src${PYTHONPATH:+:$PYTHONPATH}" $run "$@"); }

try "$tmp/old" "$@" > "$tmp/before.log" 2>&1; before=$?
try "$PWD" "$@" > "$tmp/after.log" 2>&1; after=$?

echo "without the fix: exit $before"
echo "with the fix:    exit $after"
if [ $before = 0 ]; then echo "NO: the test passes without the fix"; exit 1; fi
case " $RED " in *" $before "*) ;; *)
  tail -15 "$tmp/before.log"; echo "CAN'T TELL: the test didn't run without the fix"; exit 2;; esac
if grep -q '^ERROR ' "$tmp/before.log"; then
  grep '^ERROR ' "$tmp/before.log"; echo "CAN'T TELL: the test broke before it got to the bug"; exit 2; fi
if [ $after != 0 ]; then tail -15 "$tmp/after.log"; echo "NO: the test fails with the fix too"; exit 1; fi
echo "it failed like this:"
grep -E '^(E  |FAILED )' "$tmp/before.log" | head -8
tail -1 "$tmp/before.log"
echo "YES: red, then green. Is that the failure from the ticket?"
