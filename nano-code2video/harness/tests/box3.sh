#!/bin/bash
# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

# Sandbox for the fix-exploration sessions (a variant of the harness's box.sh; the harness's own file is not used
# and not changed). Inside, only these are visible:
#   ~/work        <- WORKDIR (read-write)
#   ~/.codex      <- SESSION_HOME (read-write): the CODEX_HOME of this session and of the judge calls it makes
#   ~/kit         <- WORKDIR/harness/kit (read-write: the session's own copy of the kit, so that patched kit scripts run)
#   ~/blender     <- Blender 4.5 LTS (read-only)    ~/codex <- Codex CLI package (read-only)
#   ~/bin/ffmpeg  <- static ffmpeg (read-only)      ~/assets <- the harness's library of CC0 material (read-only)
#   ~/.cache, ~/.nv <- caches (read-write)
#   BOX_RO="SRC:REL [SRC:REL ...]" adds read-only views of folders at ~/work/REL
# Every real home under /home, the account's real home wherever it is and the shared filesystems of the site file (box.hide) are hidden. usage: box3.sh WORKDIR SESSION_HOME CACHE_DIR CMD [ARGS...]
set -euo pipefail
SITE=$(python3 "$(dirname "$(readlink -f "$0")")/../siteconf.py" sh) || exit 78      # this cluster's paths, from the site file (docs/SITE.md)
eval "$SITE"
PKG=$SITE_CODEX_PKG
AS=${BOX_ASSETS:-$(dirname "$(readlink -f "$0")")/../../../assets}   # the library beside the harness root this tree belongs to (ROOT/exp/NAME/tests)
FF=$SITE_FFMPEG
W=$(readlink -f "$1"); CH=$(readlink -f "$2"); CA=$(readlink -f "$3"); shift 3
mkdir -p "$CA/cache" "$CA/nv" "$W/harness/kit"
B=/home/c2v
args=(--ro-bind / / --dev-bind /dev /dev --proc /proc --tmpfs /tmp --tmpfs /var/tmp
  --tmpfs /home --tmpfs "$B")
for a in ${SITE_ALIASES[@]+"${SITE_ALIASES[@]}"}; do args+=(--symlink "$B" "$a"); done      # box.aliases: earlier names of this home
for h in ${SITE_HIDE[@]+"${SITE_HIDE[@]}"}; do if [ -e "$h" ]; then args+=(--tmpfs "$h"); fi; done      # box.hide of the site file
# The real home (`home` of the site file) is hidden wherever it is: under /home it already is, and so it is below a
# folder hidden just above; anywhere else an empty folder is put in its place. The session never sees the logins.
RH=$(readlink -f "$SITE_HOME" 2>/dev/null || true)
for h in /home ${SITE_HIDE[@]+"${SITE_HIDE[@]}"}; do case "$RH/" in "${h%/}"/*) RH= ;; esac; done
if [ -n "$RH" ] && [ "$RH" != / ] && [ -d "$RH" ]; then args+=(--tmpfs "$RH"); fi
args+=(--bind "$W" "$B/work" --bind "$CH" "$B/.codex"
  --tmpfs "$B/.codex/plugins" --tmpfs "$B/.codex/cache"
  --bind "$CA/cache" "$B/.cache" --bind "$CA/nv" "$B/.nv"
  --ro-bind "$SITE_BLENDER" "$B/blender" --ro-bind "$PKG" "$B/codex" --bind "$W/harness/kit" "$B/kit")
args+=(--dir "$B/bin")
[ -d "$AS" ] && args+=(--ro-bind "$AS" "$B/assets")
[ -f "$FF" ] && args+=(--ro-bind "$FF" "$B/bin/ffmpeg")
for pair in ${BOX_RO:-}; do
  src=$(readlink -f "${pair%%:*}"); rel=${pair#*:}
  [ -d "$src" ] || continue
  mkdir -p "$W/$rel"
  args+=(--ro-bind "$src" "$B/work/$rel")
done
args+=(--unshare-pid --unshare-ipc --die-with-parent --chdir "$B/work"
  --clearenv --setenv HOME "$B" --setenv USER c2v --setenv LANG C.UTF-8 --setenv TERM dumb
  --setenv PATH "$B/codex/bin:$B/codex/codex-path:$B/bin:$B/blender:$B/kit:/usr/local/bin:/usr/bin:/bin"
  --setenv PYTHONDONTWRITEBYTECODE 1)
[ -d /run/munge ] && args+=(--tmpfs /run/munge)          # no job submissions from inside
for v in CUDA_VISIBLE_DEVICES http_proxy https_proxy no_proxy HTTP_PROXY HTTPS_PROXY NO_PROXY PILOT_FAKE PILOT_FAKE_SLEEP; do
  [ -n "${!v:-}" ] && args+=(--setenv "$v" "${!v}")
done
exec "$SITE_BWRAP" "${args[@]}" "$@"
