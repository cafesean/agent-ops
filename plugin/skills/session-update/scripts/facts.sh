#!/usr/bin/env bash
# facts.sh [repo-or-worktree ...] - everything session-update needs that a program can find, in one call.
# Prints: the session file of THIS session, its headings and last_updated; the lines the user typed since then (when a
# steering export exists); git state of each folder given (default: the current one); what lies only in a temp folder; programs this session still runs (name and script only: arguments can hold secrets).
# Reads only, but for the steering export it refreshes. A part that cannot be read says so; it is never left out silently.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
eval "$(bash "$HERE/../../session-start/scripts/locations.sh")"
name="${SESSION_NAME:-${COS_WORKER:-}}"
echo "now: $(date '+%Y-%m-%d %H:%M %z') · session: ${name:-unknown (set SESSION_NAME)}"

echo; echo "## Session file"
f=""
if [ -f "$CURRENT_SESSION" ]; then
  while IFS= read -r c; do
    [ -n "$c" ] || continue
    case "$c" in /*) p="$c";; *) p="$SESSIONS_DIR/$c";; esac
    [ -f "$p" ] || continue
    if [ -n "$name" ]; then
      sed -n '2,/^---$/p' "$p" | grep -Eq "^session: *[\"']?$name[\"']? *$" && f="$p"
    fi
  done < <(tail -60 "$CURRENT_SESSION")
fi
if [ -n "$f" ]; then
  since="$(sed -n 's/^last_updated: *//p' "$f" | head -1 | tr -d "\"'")"
  echo "file: $f"; echo "last_updated: ${since:-none}"; echo "headings:"; grep -nE '^#{2,3} ' "$f" | tail -40
else
  since=""
  echo "none names this session (frontmatter session: ${name:-<name>}). The last ones registered; take yours, or run session-start:"
  tail -5 "$CURRENT_SESSION" 2>/dev/null
fi

echo; echo "## Home of this work (source of truth)"
home=""; [ -z "$f" ] || home="$(sed -n '2,/^---$/p' "$f" | sed -n 's/^home: *//p' | head -1 | sed 's/ *#.*//' | tr -d "\"'")"
if [ -z "$home" ]; then echo "none named (frontmatter home: of the session file): name the page that holds plan, state and tracker, or make one"
else
  h="$home"; for r in "" "${REPO_ROOT:-$PWD}/"; do [ -f "$r$home" ] && { h="$r$home"; break; }; done
  if [ ! -f "$h" ]; then echo "$home: not found from here"
  else
    changed="$(date -r "$h" '+%Y-%m-%d %H:%M' 2>/dev/null)"; day="$(sed -n 's/^date: *//p' "$f" | head -1 | tr -d "\"'")"
    last="$(printf '%s' "${since:-$day}" | tr T ' ' | cut -c1-16)"
    if [[ "$changed" < "$last" ]]; then echo "$h: last changed $changed, before your last update: bring its state up to date now"; else echo "$h: last changed $changed"; fi
  fi
fi

echo; echo "## Typed by the user since then"
exp="${COS_DIR:-}/steering/$name.md"
if [ -n "${COS_DIR:-}" ] && [ -n "$name" ]; then
  se="$(ls -d "${CLAUDE_CONFIG_DIR:-$HOME/.claude}"/plugins/cache/*/chief-of-staff/*/skills/chief-of-staff/scripts/steering-export.py 2>/dev/null | sort -V | tail -1)"
  [ -z "$se" ] || python3 "$se" "$name" >/dev/null 2>&1 || echo "(the export did not run; the lines below may be old)"
fi
if [ -n "$name" ] && [ -f "$exp" ]; then
  awk -v s="$(printf '%s' "$since" | tr T ' ' | cut -c1-16)" '
    /^## [0-9]+ · /{ split($0,a," · "); on=(substr(a[2],1,16)>=s && $0 ~ /typed|button/) } on' "$exp"
else echo "no export: take them from this conversation, word for word"; fi

echo; echo "## Git"
[ $# -gt 0 ] || set -- "$PWD"
for d in "$@"; do
  if ! git -C "$d" rev-parse --git-dir >/dev/null 2>&1; then echo "$d: no git repository"; continue; fi
  echo "$d"
  git -C "$d" status -sb 2>/dev/null | head -25
  git -C "$d" log -5 --format='%h %ad %s' --date=format:'%m-%d %H:%M' 2>/dev/null
done

echo; echo "## Only in a temp folder (gone after a restart)"
tmp="$(find "${CLAUDE_TMP_ROOT:-/private/tmp/claude-$(id -u)}" -maxdepth 3 -type d -path "*/${CLAUDE_CODE_SESSION_ID:-none}/scratchpad" 2>/dev/null | head -1)"
own=""; [ -z "$tmp" ] || own="$(find "$tmp" -maxdepth 2 -type f \( -name '*.py' -o -name '*.sh' -o -name '*.js' -o -name '*.ts' -o -name '*.md' -o -name '*.sql' -o -name '*.patch' \) -not -path '*/.git/*' -not -path '*/node_modules/*' -exec ls -t {} + 2>/dev/null | head -20)"
named=""; [ -z "$f" ] || named="$(grep -oE '/(private/)?(tmp|var/folders)/[A-Za-z0-9_./@+-]+' "$f" | sed 's/[.]*$//' | sort -u | head -20)"
if [ -n "$own$named" ]; then
  [ -z "$own" ] || { echo "programs and notes you wrote in $tmp:"; printf '%s\n' "$own" | sed "s|^$tmp/|  |"; }
  [ -z "$named" ] || { echo "named in your session file, so the next one looks for them there:"; printf '%s\n' "$named"; }
  echo "What is used again or needed by the next one moves to the home of this work or its repository now; write the new path. The rest may go."
else echo "none"; fi

echo; echo "## Still running, started by this session"
pid=$$; top=""
while [ "${pid:-0}" -gt 1 ]; do
  case "$(ps -o comm= -p "$pid" 2>/dev/null)" in *claude*) top=$pid; break;; esac
  pid="$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')"
done
if [ -n "$top" ]; then
  ps -Ao pid=,ppid=,etime=,command= | awk -v t="$top" -v me=$$ '
    { p[$1]=$2; l[$1]=$0 } END { for (i in p) { q=i; n=0; mine=0; while (q>1 && n++<40) { if (q==me) mine=1; if (q==t) { if (i!=t && !mine) { m=split(l[i],w," "); a=(m>4 && w[5] ~ /^[A-Za-z0-9_.\/-]+$/ && length(w[5])<160) ? w[5] : ""; print w[1], w[3], w[4], a }; break } q=p[q] } } }' \
    | grep -viE 'mcp|caffeinate' | head -20 || true
  echo "(helpers and watches inside the session are not processes: add the ones you started)"
else echo "unknown: no claude process above this shell"; fi
