#!/usr/bin/env bash
# ck-quiet: a ⟦CK⟧ keep-warm ping adds nothing to a seed. cos-ck injects nothing into a seed (COS_WORKER *-seed) and
# agent-rule stays silent on any prompt starting ⟦CK⟧, even one that names agents.
set -uo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")/../hooks" && pwd)"
fail=0; ok() { echo "ok   $1"; }; bad() { echo "FAIL $1"; fail=1; }
CK='{"hook_event_name":"UserPromptSubmit","prompt":"⟦CK⟧"}'
o=$(printf '%s' "$CK" | COS_WORKER=m-agents-seed CLAUDE_CONFIG_DIR=/nonexistent bash "$H/run.sh" UserPromptSubmit 30 --only cos-ck 2>/dev/null)
[ -z "$o" ] && ok "cos-ck: a seed gets no protocol" || bad "cos-ck seed: ${o:0:80}"
CFG=$(mktemp); trap 'rm -f "$CFG"' EXIT
o=$(printf '%s' "$CK" | AGENT_OPS_CONFIG="$CFG" COS_WORKER=m-x-lead-1 CLAUDE_CONFIG_DIR=/nonexistent bash "$H/run.sh" UserPromptSubmit 30 --only cos-ck 2>/dev/null)
printf '%s' "$o" | grep -q additionalContext && ok "cos-ck: a worker still gets the protocol" || bad "cos-ck worker got nothing"
o=$(printf '%s' "$CK" | AGENT_OPS_CONFIG=/nonexistent COS_WORKER=m-x-lead-1 CLAUDE_CONFIG_DIR=/nonexistent bash "$H/run.sh" UserPromptSubmit 30 --only cos-ck 2>/dev/null)
[ -z "$o" ] && ok "cos-ck: silent without the agent-ops config (chief-of-staff injects its own)" || bad "cos-ck without config: $o"
o=$(printf '%s' '{"prompt":"⟦CK⟧ no reply (agents seed)"}' | bash "$H/run.sh" UserPromptSubmit 30 --only agent-rule)
[ -z "$o" ] && ok "agent-rule: silent on a ⟦CK⟧ prompt" || bad "agent-rule on ⟦CK⟧: $o"
o=$(printf '%s' '{"prompt":"fix the agents roles"}' | bash "$H/run.sh" UserPromptSubmit 30 --only agent-rule)
printf '%s' "$o" | grep -q additionalContext && ok "agent-rule: a real agents prompt still gets the pointer" || bad "agent-rule real prompt: $o"
HB=$(mktemp -d)
AGENT_OPS_CONFIG=/nonexistent COS_WORKER=m-x-lead-1 COS_HEARTBEAT_DIR="$HB" CLAUDE_CONFIG_DIR=/nonexistent bash "$H/run.sh" Stop 30 --only cos-heartbeat </dev/null
[ ! -e "$HB/m-x-lead-1" ] && ok "cos-heartbeat: silent without the agent-ops config" || bad "cos-heartbeat ran without config"
AGENT_OPS_CONFIG="$CFG" COS_WORKER=m-x-lead-1 COS_HEARTBEAT_DIR="$HB" CLAUDE_CONFIG_DIR=/nonexistent bash "$H/run.sh" Stop 30 --only cos-heartbeat </dev/null
[ -e "$HB/m-x-lead-1" ] && ok "cos-heartbeat: touches with the config" || bad "cos-heartbeat with config did not touch"
rm -rf "$HB"
exit $fail
