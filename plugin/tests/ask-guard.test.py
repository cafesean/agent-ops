#!/usr/bin/env python3
"""ask-guard: the re-check line of a new ask, and the row of a question that lives in an app. Run: python3 plugin/tests/ask-guard.test.py"""
import json
import os
import subprocess
import sys
import tempfile

HOOK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks", "ask-guard.py")
D = tempfile.mkdtemp()
os.makedirs(os.path.join(D, "tasks"))
FILE = os.path.join(D, "tasks", "x.md")
with open(FILE, "w") as f:
    f.write("---\nasks:\n---\n")
ROW = '  - id: a4\n    needs: q_%s\n    what: "in the app"\n    status: open\n' % ("0A" * 13)
PLAIN = '  - id: a5\n    what: "Which colour?"\n    status: open\n'
FAILS = 0


def check(name, new, want):
    global FAILS
    inp = {"tool_name": "Edit", "tool_input": {"file_path": FILE, "old_string": "asks:\n", "new_string": "asks:\n" + new}}
    p = subprocess.run([sys.executable, HOOK], input=json.dumps(inp), capture_output=True, text=True, env={**os.environ, "COS_DIR": D})
    got = "deny" if "deny" in p.stdout else "allow"
    print(("ok   " if got == want else "FAIL ") + name)
    FAILS += got != want


check("the row of a question in the app passes", ROW, "allow")
check("an ordinary ask without a re-check line does not", PLAIN, "deny")
check("nor beside a row of the app", ROW + PLAIN, "deny")
check("an ordinary ask with evidence passes", PLAIN + '    evidence: "the shelf"\n', "allow")
check("the words alone, without the id of a question, do not", ROW.replace("needs: q_", "note: q_"), "deny")
check("the id with other words does not", ROW.replace("in the app", "Shall we paint?"), "deny")
sys.exit(1 if FAILS else 0)
