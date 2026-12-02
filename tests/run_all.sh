#!/usr/bin/env bash
# Runs every test of the pharmacy. Needs only Python 3. Each test builds its own fake data in a temporary folder
# (set TMPDIR to choose where) and never touches your system: the vaccines are only pointed at fake files, fake commands and a fake local server.
cd "$(dirname "$0")" || exit 2
bad=0
out=$(mktemp) || exit 2
for t in test_*.py; do
  if python3 -I -W ignore "$t" >"$out" 2>&1; then echo "ok    $t"; else echo "FAIL  $t"; cat "$out"; bad=1; fi
done
rm -f "$out"
exit $bad
