#!/usr/bin/env python3
"""agent-refusal-warn - PreToolUse hook on Edit, Write, MultiEdit. Warns, and only warns, when an agent-touching file gets refusal
wording: the no-refusals rule says tools return facts and the owner decides. Other files: no output, exit 0."""
import json
import re
import sys

try:
    d = json.load(sys.stdin)
except ValueError:
    sys.exit(0)
ti = d.get("tool_input") or {}
if not re.search(r"(agent|role|tool-authoring|review)", ti.get("file_path") or "", re.I):
    sys.exit(0)
tool = d.get("tool_name") or ""
if tool == "MultiEdit":
    new = " ".join((e.get("new_string") or "") for e in ti.get("edits") or [])
else:
    new = ti.get("content" if tool == "Write" else "new_string") or ""
hits = sorted(set(m.lower() for m in re.findall(r"\b(refus\w*|rejects?|rejected|blocks?|blocked)\b", new, re.I)))
if hits:
    msg = ("Refusal wording in an agent file (" + ", ".join(hits) + "). The no-refusals rule: tools return facts "
           "{status, reason, options|next} and the owner decides. Rewrite as a fact or a named owner decision. Warning only.")
    print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": msg}}, ensure_ascii=False))
