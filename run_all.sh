#!/usr/bin/env bash
# Launcher for "Concorde Chases the Sun".
# Runs only the code in this checkout. It installs no packages and never
# downloads music. C2V_SCORE, if set, is read by the Python code.
set -euo pipefail

usage() {
  cat <<'EOF'
Usage: ./run_all.sh [COMMAND]
       ./run_all.sh STEP [ARGS...]

With no command, runs the "all" step.

Commands (no extra arguments):
  check       Offline: verify SHA256SUMS, then run the film check and tests
  fetch       Install the public inputs into assets/
  inputs      Verify the public inputs in assets/

Steps (extra arguments are passed to "python -m film STEP"):
  all, native, audio, optical, sea, map, wing, roof, light,
  encode, mux, verify

Options:
  -h, --help  Show this help

Environment:
  PYTHON      Python executable (default: python3)
  C2V_WORK    Work directory (default: out/ in this checkout)
  C2V_SCORE   Absolute path to your local copy of the matching recording.
              Leave unset to build with effects only

Relative PYTHON and C2V_WORK paths start at the checkout root.
EOF
}

die() {
  printf 'run_all.sh: %s\n' "$1" >&2
  printf 'Run ./run_all.sh --help for usage.\n' >&2
  exit 2
}

cmd="${1-all}"
if (( $# > 0 )); then
  shift
fi

# Reject bad input before doing any work.
case "$cmd" in
  -h | --help)
    usage
    exit 0
    ;;
  check | fetch | inputs)
    if (( $# > 0 )); then
      die "'$cmd' takes no extra arguments"
    fi
    ;;
  all | native | audio | optical | sea | map | wing | roof | light | encode | mux | verify)
    ;;
  *)
    die "unknown command: '$cmd'"
    ;;
esac

unset CDPATH
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

python_bin="${PYTHON:-python3}"
if ! command -v -- "$python_bin" >/dev/null 2>&1; then
  die "Python executable not found: '$python_bin'"
fi

work="${C2V_WORK:-$PWD/out}"
if [[ "$work" != /* ]]; then
  work="$PWD/$work"
fi

case "$cmd" in
  check)
    sha256sum --quiet -c SHA256SUMS
    "$python_bin" -m film check --work "$work"
    "$python_bin" -m unittest film.test_edit film.map.test_chart
    printf 'check: passed\n'
    ;;
  fetch)
    exec "$python_bin" -m film.fetch fetch
    ;;
  inputs)
    exec "$python_bin" -m film.fetch verify
    ;;
  *)
    exec "$python_bin" -m film "$cmd" --work "$work" "$@"
    ;;
esac
