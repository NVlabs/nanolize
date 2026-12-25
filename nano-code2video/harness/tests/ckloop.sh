#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# The loop of tests/ck.sh, run inside its sandbox:   bash ~/work/tree/tests/ckloop.sh ["TEST TEST ..."]
# One line per test (NAME PASS|FAIL SECONDS s; a test stopped at its time limit is a FAIL that says so), the end of
# the log of a test that did not pass, and a last line that is the verdict of the whole run:
#   RESULT PASS: ran 12, passed 12, failed 0, timed out 0
#   RESULT FAIL: ran 12, passed 10, failed 1, timed out 1; not found: NAME; the tree does not compile
# The exit code is 0 for RESULT PASS only: the tree compiles, and every test that was asked for ran and passed. A name
# of the selection that is no test, and a run of no test at all, are failures: a green line means that what was asked
# for was checked. How a single test runs is as it was. CK_LIMIT: the seconds one test may take (900; the test of
# this file, tests/more/ck_verdict.py, asks for less).
cd ~/work || exit 2
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
export C2V_SITE=$HOME/work/tree/site.json      # tests/ck.sh put it there; a test that copies programs elsewhere still finds it
py=$HOME/blender/4.5/python/bin/python3.11
limit=${CK_LIMIT:-900}
ran=0; passed=0; failed=0; late=0; why=
$py -m compileall -q tree && echo "Compilation PASS" || { echo "Compilation FAIL"; why="; the tree does not compile"; }
sel=" ${1:-} "; found=" "
for t in tree/tests/core/[0-9][0-9]-*.py tree/tests/more/*.py; do
  [ -f "$t" ] || continue
  n=$(basename $t .py)
  case "$n" in fixture*|_*) continue;; esac
  if [ "$sel" != "  " ]; then case "$sel" in *" $n "*) ;; *) continue;; esac; fi
  found="$found$n "; ran=$((ran+1))
  s=$(date +%s)
  timeout $limit $py $t ~/work/tree > log.$n 2>&1; rc=$?
  if [ $rc -eq 0 ]; then passed=$((passed+1)); echo "$n PASS $(($(date +%s)-s)) s"
  elif [ $rc -eq 124 ]; then late=$((late+1)); echo "$n FAIL $(($(date +%s)-s)) s (stopped at its limit of $limit s)"; tail -6 log.$n
  else failed=$((failed+1)); echo "$n FAIL $(($(date +%s)-s)) s"; tail -6 log.$n; fi
done
missing=
for n in ${1:-}; do case "$found" in *" $n "*) ;; *) missing="$missing $n";; esac; done
[ -n "$missing" ] && why="; not found:$missing$why"
[ $ran -eq 0 ] && why="; no test ran$why"
if [ -z "$why" ] && [ $failed -eq 0 ] && [ $late -eq 0 ]; then verdict=PASS; else verdict=FAIL; fi
echo "RESULT $verdict: ran $ran, passed $passed, failed $failed, timed out $late$why"
[ $verdict = PASS ]
