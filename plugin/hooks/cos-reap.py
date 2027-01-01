#!/usr/bin/env python3
"""cos-reap - Stop + SessionEnd hook for chief-spawned workers (env COS_WORKER); any other session: nothing. No stdout, always
exit 0, never holds the turn.
  SessionEnd with reason clear or resume: nothing (the session goes on). Any other SessionEnd (exit, logout, pane closed): the
    same check as Stop, so a worker that ends right after DONE/PARKED is still reaped.
  Stop: when the task file's latest report status is DONE or PARKED, or the task is parked, schedule ONE detached
    `reap.sh --only NAME` in COS_REAP_DELAY_S (240) s, which runs `stop.sh NAME DONE|PARKED` with every gate (never --force):
    sessions are closed when they are done. The look below is the cheap pre-check; reap.sh decides. A pane killed without a Stop
    (terminal quit, SIGHUP) is caught by a periodic `reap.sh` run."""
import json
import os
import re
import subprocess
import sys

ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the last report status, or task `status: parked` (a report-line PARKED counts; any later status line clears it; a
# `reap:` line quoting "STARTED" does not)
ENDED = re.compile(r"status:\s*\**\s*(?:DONE|PARKED)(?![A-Za-z])")
GOES_ON = re.compile(r"status:\s*\**\s*(?:STARTED|RESUMED|WORKING|BLOCKED|FAILED|STOPPED)")
PARKED = re.compile(r"^status:\s*parked")


def ended(path):
    done = parked = False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if "status:" not in line:
                continue
            if ENDED.search(line):
                done = True
                continue
            if GOES_ON.search(line):
                done = False
            if PARKED.search(line):
                parked = True
    return done or parked


def main():
    name = os.environ.get("COS_WORKER") or ""
    reap = os.path.join(ROOT, "skills", "chief-of-staff", "scripts", "reap.sh")
    if not re.fullmatch(r"[a-z0-9-]+", name) or not os.path.isfile(reap):
        return
    ev = json.load(sys.stdin)
    event = ev.get("hook_event_name")
    if event == "SessionEnd" and ev.get("reason") in ("clear", "resume"):
        return
    if os.path.isfile(os.environ.get("COS_REPORT_FILE") or "") and ended(os.environ["COS_REPORT_FILE"]):
        subprocess.run(["bash", reap, "--schedule", name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, AttributeError):
        pass
