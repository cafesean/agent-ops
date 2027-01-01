#!/usr/bin/env python3
"""run - the one process this plugin starts per hook event.

  run.py EVENT SECONDS [--only NAME]     hook input JSON on stdin, one merged hook answer on stdout, always exit 0

hooks.json holds one row per event and calls this file; table.json beside it lists the hooks of each event. They run here one
after the other inside this process. Before this, each hook was its own process (over 20 per Bash call); on a busy Mac they
waited for each other past their timeouts, and every timeout stood as a "hook error" in the pane.

table.json: {"hooks": {"EVENT": [{"matcher": "Bash|Edit", "hooks": [{"command": "x-guard.py [args]", "timeout": 5, "if": REGEX, "env": {NAME: REGEX}}]}]}}
  matcher   as Claude Code reads it: "" or "*" = every tool, names joined with |, else a regular expression
  timeout   the seconds that hook gets; over it the hook is stopped, the next one runs, and hook-run.log gets a line
  if        the raw input must match, else the hook is not loaded (a cheap look before an expensive one)
  env       every variable named must match its expression ("." = is set)
  must      a wall, not a reminder: when it is stopped or breaks, the call is refused (its answer not shown) instead of let through
SECONDS is the total for the event and lies under the timeout in hooks.json, so Claude Code never has to stop this process.

Fails open: a missing file, an error or a hook over its time lets the call go on. Merging: deny beats ask beats allow and ends the
row; reasons, context and system messages are joined.
--only NAME runs only the rows whose command starts with NAME (for tests)."""
import importlib.machinery
import io
import json
import os
import re
import signal
import sys
import time
import types

BEGAN = time.monotonic()
HERE = os.path.dirname(os.path.abspath(__file__))
SLOW_S = 2.0          # a hook that takes longer gets a line in hook-run.log
STOP_AS_FEEDBACK = False   # True once a live session showed that Stop feedback keeps the turn going and sets stop_hook_active
LOG_BYTES = 1000000   # the log starts again past this size; the last one is kept as .1


class Late(BaseException):
    """The time of a hook is over. Not an Exception: a hook's own "except Exception" must not swallow it."""


def late(*_):
    raise Late()


def log(line):
    try:
        d = os.environ.get("COS_STATE_DIR") or os.path.join(os.path.expanduser("~"), ".claude", "chief-of-staff")
        if not os.path.isdir(d):
            return
        p = os.path.join(d, "hook-run.log")
        if os.path.exists(p) and os.path.getsize(p) > LOG_BYTES:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            f.write("%s %s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), os.environ.get("COS_WORKER") or "-", line))
    except OSError:
        pass


def matches(matcher, tool):
    if not matcher or matcher == "*":
        return True
    if re.fullmatch(r"[\w|, -]+", matcher):
        return tool in re.split(r"[|,]\s*", matcher)
    return re.search(matcher, tool) is not None


def rows(event, tool, raw, only=None):
    """(command, seconds, must) of each hook that applies."""
    with open(os.path.join(HERE, "table.json"), encoding="utf-8") as f:
        table = json.load(f)
    for group in table["hooks"].get(event, []):
        if not matches(group.get("matcher"), tool):
            continue
        for h in group["hooks"]:
            if only and not h["command"].startswith(only):
                continue
            if any(not re.search(rx, os.environ.get(k) or "") for k, rx in (h.get("env") or {}).items()):
                continue
            if h.get("if") and not re.search(h["if"], raw):
                continue
            yield h["command"], h.get("timeout") or 5, h.get("must")


def call(command, raw, seconds):
    """Run one hook file in this process. (stdout, stderr, exit code)."""
    argv = command.split()
    path = os.path.join(HERE, argv[0])
    code = importlib.machinery.SourceFileLoader("__main__", path).get_code("__main__")   # keeps the compiled file in __pycache__
    mod = types.ModuleType("__main__")
    mod.__file__ = path
    out, err, rc = io.StringIO(), io.StringIO(), 0
    keep = (sys.argv, sys.stdin, sys.stdout, sys.stderr, list(sys.path), dict(os.environ), os.getcwd(), sys.modules.get("__main__"))
    sys.argv, sys.stdin, sys.stdout, sys.stderr = [path] + argv[1:], io.TextIOWrapper(io.BytesIO(raw), "utf-8", "replace"), out, err
    sys.path.insert(0, HERE)
    sys.modules["__main__"] = mod
    timer = getattr(signal, "setitimer", None)   # Windows has none: there only the timeout in hooks.json holds
    if timer:
        signal.signal(signal.SIGALRM, late)
        timer(signal.ITIMER_REAL, max(seconds, 0.05))
    try:
        exec(code, mod.__dict__)
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
    finally:
        if timer:
            timer(signal.ITIMER_REAL, 0)
        sys.argv, sys.stdin, sys.stdout, sys.stderr = keep[:4]
        sys.path[:] = keep[4]
        if dict(os.environ) != keep[5]:
            os.environ.clear()
            os.environ.update(keep[5])
        os.chdir(keep[6])
        sys.modules["__main__"] = keep[7]
    return out.getvalue(), err.getvalue(), rc


class Answer:
    """The one answer made of what the hooks said."""
    RANK = {"deny": 3, "ask": 2, "defer": 1, "allow": 0}

    def __init__(self, event):
        self.event, self.top, self.own, self.context, self.said, self.reasons, self.perm = event, {}, {}, [], [], [], None

    def add(self, out, err, rc):
        if rc == 2:
            self.refuse((err or out).strip() or "refused by a hook")
            return
        text = out.strip()
        if rc or not text:
            return
        try:
            d = json.loads(text)
        except ValueError:
            d = None
        if not isinstance(d, dict):
            if self.event in ("UserPromptSubmit", "SessionStart"):   # plain text is context there
                self.context.append(text)
            return
        own = d.pop("hookSpecificOutput", None) or {}
        if d.get("systemMessage"):
            self.said.append(d.pop("systemMessage"))
        why = d.pop("reason", None)
        if d.pop("decision", None) == "block":
            self.refuse(why or "refused by a hook")
        self.top.update(d)
        own.pop("hookEventName", None)
        if own.get("additionalContext"):
            self.context.append(own.pop("additionalContext"))
        perm, why = own.pop("permissionDecision", None), own.pop("permissionDecisionReason", None)
        if perm:
            self.permit(perm, why)
        self.own.update(own)

    def unchecked(self, command):
        """A wall gave no answer."""
        say = "%s did not finish, so this call was not checked. Run it again on its own." % command.split()[0]
        if self.event == "PreToolUse":
            self.permit("deny", say)
        elif self.event == "PostToolUse":
            self.own.update(updatedToolOutput=say, updatedMCPToolOutput=say)

    def permit(self, perm, why):
        if self.perm is None or self.RANK.get(perm, 0) > self.RANK.get(self.perm, 0):
            self.perm, self.reasons = perm, []
        if why and perm == self.perm:
            self.reasons.append(why)

    def refuse(self, why):
        if self.event == "PreToolUse":
            self.permit("deny", why)
        else:
            self.perm = "block"
            self.reasons.append(why)

    def text(self, codex):
        d, own = dict(self.top), dict(self.own)
        why = "\n\n".join(self.reasons)
        if self.perm == "block":
            if self.event == "Stop" and STOP_AS_FEEDBACK and not codex:
                self.context.append(why)
            else:
                d.update(decision="block", reason=why)
        elif self.perm:
            own["permissionDecision"] = self.perm
            if why:
                own["permissionDecisionReason"] = why
        if self.context:
            own["additionalContext"] = "\n\n".join(self.context)
        if self.said:
            d["systemMessage"] = "\n".join(self.said)
        if own:
            d["hookSpecificOutput"] = dict(own, hookEventName=self.event)
        return json.dumps(d, ensure_ascii=False) if d else ""


def main():
    event, total = sys.argv[1], float(sys.argv[2])
    only = sys.argv[4] if sys.argv[3:4] == ["--only"] else None
    raw = sys.stdin.buffer.read()
    pipe = os.dup(1)              # the answer goes here; a program a hook starts gets no hold of it, so nobody waits for that program
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    text = raw.decode("utf-8", "replace")
    try:
        data = json.loads(text)
    except ValueError:
        data = {}
    data = data if isinstance(data, dict) else {}
    answer = Answer(event)
    for command, seconds, must in rows(event, str(data.get("tool_name") or ""), text, only):
        left = total - (time.monotonic() - BEGAN)
        if left <= 0:
            log("%s: %.0f s are over before %s" % (event, total, command))
            if must:
                answer.unchecked(command)
                break
            continue   # a wall further down is still named
        t = time.monotonic()
        try:
            answer.add(*call(command, raw, min(seconds, left)))
        except Late:
            log("%s: %s stopped after %.1f s" % (event, command, time.monotonic() - t))
            if must:
                answer.unchecked(command)
        except Exception as e:  # noqa: BLE001 - one broken hook never holds the others or the call
            log("%s: %s failed: %s: %s" % (event, command, type(e).__name__, str(e)[:200]))
            if must:
                answer.unchecked(command)
        if time.monotonic() - t > SLOW_S:
            log("%s: %s took %.1f s" % (event, command, time.monotonic() - t))
        if answer.perm == "deny":
            break
    said = answer.text(os.path.basename(str(data.get("transcript_path") or "")).startswith("rollout-"))   # Codex names its transcripts so
    if said:
        os.write(pipe, (said + "\n").encode("utf-8", "replace"))


if __name__ == "__main__":
    try:
        main()
    except BaseException as e:  # noqa: BLE001 - fails open, always
        log("%s: run.py failed: %s: %s" % (" ".join(sys.argv[1:3]), type(e).__name__, str(e)[:200]))
    os._exit(0)
