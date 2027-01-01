#!/bin/bash
# run.sh EVENT SECONDS - what hooks.json starts, once per event: find python 3, read the config, hand over to run.py.
# AGENT_OPS_ON=1    the agent-ops config exists ($AGENT_OPS_CONFIG, else ~/.claude/agent-ops/config.env): the cos-* hooks are on.
#                   The config is sourced (exported, never printed), so its keys reach the hooks.
# AGENT_OPS_SOLO=1  and no chief-of-staff plugin is enabled here. That plugin registers its own copy of these hooks; with both on,
#                   each would run twice. table.json says which hook needs which.
# No python, no file, any error: exit 0 and no output. A hook never blocks work by being broken.
H="$(cd "$(dirname "$0")" 2>/dev/null && pwd)" || exit 0
case "$OSTYPE" in darwin*|linux*) [ -n "${COS_PYTHON:-}" ] || { command -v python3 >/dev/null 2>&1 && export COS_PYTHON=python3; };; esac
. "$H/../skills/chief-of-staff/scripts/lib/cos-os.sh" 2>/dev/null || exit 0
C="${AGENT_OPS_CONFIG:-$HOME/.claude/agent-ops/config.env}"
unset AGENT_OPS_ON AGENT_OPS_SOLO
if [ -f "$C" ]; then
  set -a; cos_source_config "$C" >/dev/null 2>&1; set +a
  export AGENT_OPS_ON=1
  grep -Eq '"chief-of-staff@[^"]*"[[:space:]]*:[[:space:]]*true' "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/settings.json" 2>/dev/null || export AGENT_OPS_SOLO=1
fi
command -v "${COS_PYTHON%% *}" >/dev/null 2>&1 || exit 0
cos_python "$H/run.py" "$@"
exit 0
