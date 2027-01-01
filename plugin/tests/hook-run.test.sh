#!/usr/bin/env bash
# hooks/run.sh + run.py + table.json: one process per event; hooks that the chief-of-staff plugin registers itself stay off beside it.
H="$(cd "$(dirname "${BASH_SOURCE[0]}")/../hooks" && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; bad=0
ok() { echo "ok $1"; }; no() { echo "FAIL $1"; bad=1; }
mkdir "$T/alone" "$T/both" "$T/hb"; echo 'COS_X=1' > "$T/config.env"
echo '{"enabledPlugins":{"agent-ops@agent-ops": true}}' > "$T/alone/settings.json"
echo '{"enabledPlugins":{"chief-of-staff@mine": true}}' > "$T/both/settings.json"
run() { AGENT_OPS_CONFIG="$1" CLAUDE_CONFIG_DIR="$2" COS_WORKER=w-1 COS_HEARTBEAT_DIR="$T/hb" bash "$H/run.sh" "$3" 30; }
DEL='{"tool_name":"Bash","tool_input":{"command":"terraform destroy"}}'
echo '{}' | run "$T/config.env" "$T/both" Stop; [ ! -e "$T/hb/w-1" ] && ok "beside chief-of-staff: no second heartbeat" || no "second heartbeat"
echo '{}' | run "$T/config.env" "$T/alone" Stop; [ -e "$T/hb/w-1" ] && ok "alone: heartbeat" || no "alone: no heartbeat"
for c in both alone; do echo "$DEL" | run "$T/config.env" "$T/$c" PreToolUse | grep -q '"deny"' && ok "destroy-guard on ($c)" || no "destroy-guard off ($c)"; done
[ -z "$(echo "$DEL" | run "$T/none" "$T/alone" PreToolUse)" ] && ok "no config: silent" || no "no config: spoke"
python3 - "$H" <<'PY' && ok "every listed file exists, every event is registered" || no "table.json and hooks.json differ"
import json, os, sys
h = sys.argv[1]
t = json.load(open(h + "/table.json"))["hooks"]
assert set(t) == set(json.load(open(h + "/hooks.json"))["hooks"])
assert all(os.path.isfile(os.path.join(h, x["command"].split()[0])) for gs in t.values() for g in gs for x in g["hooks"])
PY
for e in PreToolUse PostToolUse Stop UserPromptSubmit SessionEnd; do
  c=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['hooks'][sys.argv[2]][0]['hooks'][0]['command'])" "$H/hooks.json" "$e")
  o=$(echo '{"prompt":"hello"}' | env -i HOME="$T/alone" PATH="$PATH" CLAUDE_PLUGIN_ROOT="$H/.." sh -c "$c" 2>&1) && [ -z "$o" ] && ok "bare home: $e silent" || no "bare home: $e: $o"
done
exit $bad
