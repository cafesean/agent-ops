#!/usr/bin/env python3
"""Tests for hooks/agent-budget-guard.py: OFFLOAD denies, a chief budget pass lets the named session through.
Run: python3 plugin/tests/agent-budget-guard.test.py"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(HERE, "..", "hooks", "agent-budget-guard.py")


def run(tmp, worker, pass_text=None, own=0, mode=None, task=None):
    cos = os.path.join(tmp, "cos")
    os.makedirs(os.path.join(cos, "budget-pass"), exist_ok=True)
    pf = os.path.join(cos, "budget-pass", "lane-1")
    if os.path.exists(pf):
        os.remove(pf)
    for name, body in (("MODE", mode), (os.path.join("tasks", worker + ".md"), task)):
        p = os.path.join(cos, name)
        if os.path.exists(p):
            os.remove(p)
        if body is not None:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as f:
                f.write(body)
    if pass_text is not None:
        with open(pf, "w") as f:
            f.write(pass_text)
    claude = os.path.join(tmp, "claude")
    adir = os.path.join(claude, "projects", "-w", "sid-1", "subagents")
    os.makedirs(adir, exist_ok=True)
    for a in os.listdir(adir):
        os.remove(os.path.join(adir, a))
    for i in range(own):
        with open(os.path.join(adir, "agent-%d.jsonl" % i), "w") as f:
            f.write("{}\n")
    e = {k: v for k, v in os.environ.items() if not k.startswith("COS_")}
    e.update({"FAKE_LOAD5": "50", "FAKE_NCPU": "1", "FAKE_SUBAGENTS": "0", "COS_DIR": cos, "HOME": tmp,
              "CLAUDE_CONFIG_DIR": claude, "COS_LOAD_STATE_FILE": os.path.join(tmp, "load.state"), "COS_WORKER": worker})
    payload = json.dumps({"tool_name": "Agent", "session_id": "sid-1", "cwd": "/w", "tool_input": {}})
    out = subprocess.run([sys.executable, GUARD], input=payload, capture_output=True, text=True, env=e).stdout.strip()
    return "deny" in out


def main():
    later, earlier = int(time.time()) + 3600, int(time.time()) - 60
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        cases = [
            ("OFFLOAD with no pass denies", run(tmp, "lane-1"), True),
            ("valid pass lets its session through", run(tmp, "lane-1", "slots: 2\nexpires: %d\nby: chief\n" % later), False),
            ("valid pass, own live subagents at slots, denies",
             run(tmp, "lane-1", "slots: 2\nexpires: %d\n" % later, own=2), True),
            ("expired pass denies", run(tmp, "lane-1", "slots: 2\nexpires: %d\n" % earlier), True),
            ("pass for another session denies", run(tmp, "lane-2", "slots: 2\nexpires: %d\n" % later), True),
            ("outage lane session passes in outage", run(tmp, "lane-1", mode="outage\n", task="---\noutage_lane: true\n---\n"), False),
            ("outage lane session denied when not in outage", run(tmp, "lane-1", mode="normal\n", task="---\noutage_lane: true\n---\n"), True),
            ("other session denied in outage", run(tmp, "lane-1", mode="outage\n", task="---\nrole: lead\n---\n"), True),
        ]
        for name, got, want in cases:
            res = "ok" if got == want else "FAIL"
            ok &= got == want
            print("%s  %s (deny=%s)" % (res, name, got))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
