#!/usr/bin/env python3
"""cos-ck - UserPromptSubmit hook. When the prompt is exactly ⟦CK⟧ (the chief's check-in ping) in a chief-spawned worker (env
COS_WORKER), inject the check-in protocol read FRESH from skills/chief-of-staff/protocols/ck.md, with the worker's report file, inbox
tag and the current time filled in, so the ping is 5 characters and the worker answers with one report line, not a recap. Any other
prompt or session: no output, exit 0. A seed (name *-seed) is pinged only to keep its cache warm: no protocol, nothing added."""
import datetime
import json
import os
import sys


def main():
    w = os.environ.get("COS_WORKER") or ""
    if not w or w.endswith("-seed") or str(json.load(sys.stdin).get("prompt") or "").strip() != "⟦CK⟧":
        return
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "chief-of-staff", "protocols", "ck.md")
    with open(p, encoding="utf-8") as f:
        t = f.read().split("<!-- protocol -->", 1)[-1].strip()
    for k, v in {"{worker}": w, "{report}": os.environ.get("COS_REPORT_FILE") or f"your inbox/{w}.md",
                 "{tag}": os.environ.get("COS_TAG") or f"[?] {w}", "{now}": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}.items():
        t = t.replace(k, v)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": t}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, AttributeError):
        pass
