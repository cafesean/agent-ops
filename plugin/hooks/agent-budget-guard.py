#!/usr/bin/env python3
"""agent-budget-guard — PreToolUse(Agent|Task) hook. Caps subagent fan-out on an overloaded machine.
Active only when the agent-ops config exists (the cos-py.sh wrapper checks; it is the registered entry).

Denies a new subagent when
  (1) the load gate is OFFLOAD (skills/chief-of-staff/scripts/lib/loadgate.py: load5/cpu with
      hysteresis, ON > 1.2, OFF < 0.8 — same state file load-check.sh/spawn.sh use), or
(2) this machine already runs >= COS_MAX_LIVE_SUBAGENTS (default 8) live subagents.

Live subagent count — source: the subagent transcripts of LIVE sessions only.
  ~/.claude/sessions/<pid>.json (pid alive) → sessionId + cwd →
  ~/.claude/projects/<cwd slug>/<sessionId>/subagents/agent-*.jsonl.
  A transcript counts as live when it was written in the last COS_SUBAGENT_LIVE_WINDOW s (900)
  AND its last assistant record is not stop_reason=end_turn (a finished subagent always ends
  that way). Subagents run in-process, so there is no process to count; globbing every project
  costs >1 s, this path costs a few stats per live session.

Budget pass (a lane the chief cleared): $COS_DIR/budget-pass/<COS_WORKER> with lines `slots: N`, `expires: <epoch s>`,
`by:`, `why:`. Until it expires, that session runs up to N of its own live subagents through OFFLOAD and the cap
(the same file the chief-of-staff guard reads). While $COS_DIR/MODE reads outage, a session on the outage
(task focus_epic: = the NOW.md ONE-focus epic, or outage_lane: true) gets COS_OUTAGE_PASS_SLOTS (6) the same way.

Fails OPEN: any error → allow (no output). Escape: COS_ALLOW_SUBAGENT=1.
Test overrides: FAKE_LOAD5 / FAKE_NCPU (loadgate), FAKE_SUBAGENTS (count), COS_LOAD_STATE_FILE.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "chief-of-staff", "scripts", "lib"))

CLAUDE = os.path.expanduser(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude")
WINDOW = 900


def slug(cwd):
    return re.sub(r"[^A-Za-z0-9]", "-", cwd)


def subagent_live(path, now):
    try:
        st = os.stat(path)
        if now - st.st_mtime > WINDOW:
            return False
        with open(path, "rb") as f:
            f.seek(max(0, st.st_size - 16384))
            lines = f.read().decode("utf-8", "replace").splitlines()
        for line in reversed(lines):
            if '"assistant"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "assistant":
                continue
            return (d.get("message") or {}).get("stop_reason") != "end_turn"
        return True  # written recently, no assistant turn yet → just started
    except OSError:
        return False


def live_subagents():
    if os.environ.get("FAKE_SUBAGENTS"):
        return int(os.environ["FAKE_SUBAGENTS"])
    now = time.time()
    n = 0
    sdir = os.path.join(CLAUDE, "sessions")
    for name in os.listdir(sdir):
        if not name.endswith(".json"):
            continue
        try:
            os.kill(int(name[:-5]), 0)
        except (ValueError, ProcessLookupError):
            continue
        except PermissionError:
            pass
        try:
            with open(os.path.join(sdir, name)) as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        sid, cwd = d.get("sessionId"), d.get("cwd")
        if not sid or not cwd:
            continue
        adir = os.path.join(CLAUDE, "projects", slug(cwd), sid, "subagents")
        try:
            names = os.listdir(adir)
        except OSError:
            continue
        n += sum(1 for a in names if a.endswith(".jsonl") and subagent_live(os.path.join(adir, a), now))
    return n


def pass_dirs():
    """budget-pass dir to read: $COS_DIR's."""
    out = []
    for d in (os.environ.get("COS_DIR") or "",):
        p = os.path.join(d, "budget-pass") if d else ""
        if p and os.path.isdir(p) and os.path.realpath(p) not in [os.path.realpath(x) for x in out]:
            out.append(p)
    return out


def budget_pass(name):
    """(slots, by) from an unexpired budget-pass/<name> in pass_dirs(), else None."""
    if not name or "/" in name:
        return None
    for d in pass_dirs():
        try:
            kv = {}
            with open(os.path.join(d, name), encoding="utf-8") as f:
                for line in f:
                    k, _, v = line.partition(":")
                    kv[k.strip().lower()] = v.strip()
            if float(kv.get("expires") or 0) <= time.time():
                continue
            return int(kv.get("slots") or 0), kv.get("by") or "?"
        except (OSError, ValueError):
            continue
    return None


def outage_pass(worker):
    """(slots, by) while $COS_DIR/MODE reads outage for a session whose task works the outage: frontmatter
    focus_epic: equal to the NOW.md ONE-focus epic, or outage_lane: true. Slots = COS_OUTAGE_PASS_SLOTS (6)."""
    if not worker or "/" in worker:
        return None
    try:
        with open(os.path.join(os.environ.get("COS_DIR") or "", "MODE"), encoding="utf-8") as f:
            if f.read().strip().lower() != "outage":
                return None
    except OSError:
        return None
    head = ""
    for p in (os.environ.get("COS_REPORT_FILE") or "", os.path.join(os.environ.get("COS_DIR") or "", "tasks", worker + ".md")):
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                head = f.read(4000)
            break
        except OSError:
            continue
    fm = head.split("\n---", 1)[0] if head.startswith("---") else ""
    lane = re.search(r"^outage_lane:\s*(true|yes)\s*$", fm, re.M | re.I)
    fe = re.search(r"^focus_epic:\s*\"?([A-Z]{2,6}-\d+)", fm, re.M)
    focus = ""
    try:
        with open(os.path.join(os.environ.get("COS_DIR") or "", "NOW.md"), encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.lstrip().startswith("ONE focus"):
                    m = re.search(r"\b[A-Z]{2,6}-\d+\b", line)
                    focus = m.group(0) if m else ""
                    break
    except OSError:
        pass
    if not (lane or (fe and focus and fe.group(1) == focus)):
        return None
    slots = int(os.environ.get("COS_OUTAGE_PASS_SLOTS") or 6)
    return slots, "outage lane"


def own_live(data):
    """Live subagents of the calling session only (hook input session_id + cwd)."""
    sid, cwd = data.get("session_id"), data.get("cwd")
    if not sid or not cwd:
        return None
    adir = os.path.join(CLAUDE, "projects", slug(cwd), sid, "subagents")
    try:
        names = os.listdir(adir)
    except OSError:
        return 0
    now = time.time()
    return sum(1 for a in names if a.endswith(".jsonl") and subagent_live(os.path.join(adir, a), now))


def main():
    global WINDOW
    if os.environ.get("COS_ALLOW_SUBAGENT") == "1":
        return
    data = json.load(sys.stdin)
    if data.get("tool_name") not in ("Agent", "Task"):
        return
    WINDOW = int(os.environ.get("COS_SUBAGENT_LIVE_WINDOW") or 900)
    cap = int(os.environ.get("COS_MAX_LIVE_SUBAGENTS") or 8)

    offload, per = False, 0.0
    try:
        import loadgate
        offload, per, _l5, _n = loadgate.evaluate()
    except Exception:
        pass
    try:
        live = live_subagents()
    except Exception:
        live = -1  # unknown → don't gate on count
    if not offload and live < cap:
        return
    bp = budget_pass(os.environ.get("COS_WORKER", "")) or outage_pass(os.environ.get("COS_WORKER", ""))
    if bp:
        own = own_live(data)
        if own is not None and own < bp[0]:
            return  # chief-cleared lane: its own slots stand through OFFLOAD and the cap (pass by bp[1])
    why = "load5/core %.2f%s, %s live subagents (cap %d)" % (
        per, " = OFFLOAD" if offload else "", "?" if live < 0 else live, cap)
    reason = ("Machine overloaded (%s) — wait, or route heavy work as your user rules say. "
              "Finish with the subagents you have; retry after load5/core < %s and live < %d. "
              "(agent-budget-guard)"
              % (why, os.environ.get("COS_LOAD5_LEAVE") or "0.8", cap))
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
