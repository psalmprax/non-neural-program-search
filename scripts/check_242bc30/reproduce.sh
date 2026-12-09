#!/bin/bash
# Reproduce the measurements of docs/check_242bc30.md.
#
# Usage: reproduce.sh PYTHON REPAIRED_SRC SRC_72fdfb3 SRC_242bc30 OUT_DIR [SRC_2a8c953]
#   PYTHON         interpreter with the repository's dependencies (CI uses Python 3.12)
#   REPAIRED_SRC   src directory of the commit under test
#   SRC_72fdfb3    src directory of commit 72fdfb3 (fingerprint-only events), e.g. from `git worktree add`
#   SRC_242bc30    src directory of commit 242bc30 (the first repair attempt)
#   OUT_DIR        where the text results go; scratch ledgers go to a new temporary directory, which is left in place
#   SRC_2a8c953    optional: src directory of commit 2a8c953 (whole experiment in every event); adds a block to
#                  earlier_ledgers.txt
# The maths-routine switch needs glibc on x86-64 with a processor that has fused multiply-add.
set -u
PY="$1"; NEW="$2"; OLD="$3"; MID="$4"; OUT="$5"; FULL="${6:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
S="$(mktemp -d)"
PLAIN=""; NOFMA="glibc.cpu.hwcaps=-FMA,-FMA4"
tool() { tun="$1"; shift; GLIBC_TUNABLES="$tun" "$PY" -I "$HERE/ledger_tool.py" "$@"; }

"$PY" -I "$HERE/replay_fields.py" "$MID" "$S" > "$OUT/replay_fields_242bc30.txt" 2>&1
"$PY" -I "$HERE/replay_fields.py" "$NEW" "$S" > "$OUT/replay_fields_repaired.txt" 2>&1
"$PY" -I "$HERE/maths_routines.py" > "$OUT/maths_routines.txt" 2>&1

{
echo "Repaired code: 40 observations and 6 rejuvenations, written with one set of maths routines, reopened with both."
for writer in plain nofma; do
  [ "$writer" = plain ] && WT="$PLAIN" || WT="$NOFMA"
  echo "--- written with the $writer routines";    tool "$WT"    "$NEW" record "$S/new_$writer.sqlite" 40
  echo "--- reopened with the plain routines";     tool "$PLAIN" "$NEW" replay "$S/new_$writer.sqlite"
  echo "--- reopened with the nofma routines";     tool "$NOFMA" "$NEW" replay "$S/new_$writer.sqlite"
done
} > "$OUT/cross_library.txt" 2>&1

{
echo "A ledger written by commit 72fdfb3 (fingerprint-only events, schema 1)."
echo "--- written by 72fdfb3, plain routines";            tool "$PLAIN" "$OLD" record "$S/old.sqlite" 40
echo "--- reopened by 72fdfb3, plain routines";           tool "$PLAIN" "$OLD" replay "$S/old.sqlite"
echo "--- reopened by 72fdfb3, nofma routines (the defect)"; tool "$NOFMA" "$OLD" replay "$S/old.sqlite"
echo "--- reopened by the repaired code, plain routines"; tool "$PLAIN" "$NEW" replay "$S/old.sqlite"
echo "--- reopened by the repaired code, nofma routines"; tool "$NOFMA" "$NEW" replay "$S/old.sqlite"
echo
echo "A ledger written by commit 242bc30 (schema 1 with a state attached; never merged)."
echo "--- written by 242bc30";                            tool "$PLAIN" "$MID" record "$S/mid.sqlite" 2
echo "--- reopened by 242bc30 (its own failure)";         tool "$PLAIN" "$MID" replay "$S/mid.sqlite"
echo "--- reopened by the repaired code";                 tool "$PLAIN" "$NEW" replay "$S/mid.sqlite"
if [ -n "$FULL" ]; then
echo
echo "A ledger written by commit 2a8c953 (schema 2 with the whole experiment in every event; never merged)."
echo "--- written by 2a8c953";                            tool "$PLAIN" "$FULL" record "$S/full.sqlite" 8
echo "--- reopened by 2a8c953";                           tool "$PLAIN" "$FULL" replay "$S/full.sqlite"
echo "--- reopened by the repaired code";                 tool "$PLAIN" "$NEW" replay "$S/full.sqlite"
fi
} > "$OUT/earlier_ledgers.txt" 2>&1

{
echo "Seconds to write and to reopen a ledger, and its size. Steps are observations; one rejuvenation follows every sixth."
for steps in 40 160 640; do for tree in 72fdfb3 repaired; do
  [ "$tree" = repaired ] && SRC="$NEW" || SRC="$OLD"
  f="$S/time_${tree}_$steps.sqlite"
  a=$(date +%s.%N); tool "$PLAIN" "$SRC" record "$f" "$steps" > "$S/time.json"; b=$(date +%s.%N)
  tool "$PLAIN" "$SRC" replay "$f" > /dev/null; c=$(date +%s.%N)
  events=$("$PY" -c "import json,sys; print(json.load(open(sys.argv[1]))['events'])" "$S/time.json")
  bytes=$("$PY" -c "import json,sys; print(json.load(open(sys.argv[1]))['ledger_json_bytes'])" "$S/time.json")
  printf "%-9s steps=%-4s events=%-4s write %6.1f s  reopen %5.1f s  event text %9s bytes\n" "$tree" "$steps" "$events" "$(echo "$b - $a" | bc)" "$(echo "$c - $b" | bc)" "$bytes"
done; done
} > "$OUT/timing.txt" 2>&1

{
echo "Bytes of event text by kind of event. A rejuvenation follows every sixth observation."
echo "640 observations:"
"$PY" -I "$HERE/event_sizes.py" "$NEW" "72fdfb3=$S/time_72fdfb3_640.sqlite" "repaired=$S/time_repaired_640.sqlite"
if [ -n "$FULL" ]; then
  # The code of 2a8c953 verifies every earlier event on each append, and its events grow, so 640 take too long.
  echo "160 observations:"
  tool "$PLAIN" "$FULL" record "$S/full_160.sqlite" 160 > /dev/null
  "$PY" -I "$HERE/event_sizes.py" "$NEW" "2a8c953=$S/full_160.sqlite" "repaired=$S/time_repaired_160.sqlite"
fi
} > "$OUT/event_sizes.txt" 2>&1

"$PY" -I "$HERE/profile_write.py" "$NEW" 80 > "$OUT/profile_80_observations.txt" 2>&1
"$PY" -I "$HERE/profile_reopen.py" "$NEW" "$S/time_repaired_640.sqlite" > "$OUT/profile_reopen_747_events.txt" 2>&1
"$PY" -I "$HERE/far_observation.py" "$NEW" > "$OUT/far_observation.txt" 2>&1
"$PY" "$HERE/run_mutations.py" "$NEW" "$OUT/mutations.json" > "$OUT/mutations.txt" 2>&1
"$PY" -I "$HERE/sqlite_change_counters.py" > "$OUT/sqlite_change_counters.txt" 2>&1
"$PY" "$HERE/run_ledger_mutations.py" "$NEW" "$OUT/ledger_mutations.json" > "$OUT/ledger_mutations.txt" 2>&1
echo "done; results in $OUT, scratch ledgers in $S"
