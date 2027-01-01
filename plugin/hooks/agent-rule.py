#!/usr/bin/env python3
"""agent-rule - UserPromptSubmit hook. A prompt that touches agents, roles, guardrails, refusals or rejects gets a two-line pointer to
the no-refusals rule (skills/agent-no-refusals). The full paragraph is NOT injected, to keep session context small. Any other
prompt: no output, exit 0."""
import json
import re
import sys

try:
    p = json.load(sys.stdin).get("prompt") or ""
except (ValueError, AttributeError):
    sys.exit(0)
# a ⟦CK⟧ check-in / keep-warm ping adds nothing
if not p.lstrip().startswith("⟦CK⟧") and re.search(r"\b(agents?|roles?|guardrails?|refus\w*|reject\w*)\b", p, re.I):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
          "Agent work: facts, not refusals; the single owner decides.\n"
          "Full rule: agent-no-refusals skill (agent-ops), and the first-principle section of your agent skill."}}, ensure_ascii=False))
