#!/bin/bash
# agent-rule — UserPromptSubmit hook. A prompt that touches agents, roles, guardrails, refusals or
# rejects gets a two-line pointer to the no-refusals rule (skills/agent-no-refusals). The full paragraph is
# NOT injected, to keep session context small. Any other prompt: no output, exit 0. Never blocks.
INPUT=$(cat)
command -v python3 >/dev/null 2>&1 || exit 0
printf '%s' "$INPUT" | python3 -c '
import json, re, sys
try: p = json.load(sys.stdin).get("prompt") or ""
except Exception: sys.exit(0)
if p.lstrip().startswith("\u27e6CK\u27e7"): sys.exit(0)   # a ⟦CK⟧ check-in / keep-warm ping adds nothing
if not re.search(r"\b(agents?|roles?|guardrails?|refus\w*|reject\w*)\b", p, re.I): sys.exit(0)
ctx = ("Agent work: facts, not refusals; the single owner decides.\n"
       "Full rule: agent-no-refusals skill (agent-ops), and the first-principle section of your agent skill.")
print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": ctx}}, ensure_ascii=False))
'
exit 0
