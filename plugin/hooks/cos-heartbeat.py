#!/usr/bin/env python3
"""cos-heartbeat - PostToolUse + Stop hook. A chief-spawned worker (env COS_WORKER, set by spawn.sh's launch script) touches
$COS_HEARTBEAT_DIR/<worker> on every tool call and every turn end. Zero model tokens: no stdout, always exit 0. checkin.sh reads
the mtime and pings (⟦CK⟧) only workers silent > 30 min. Any other session: nothing."""
import os
import re

name, d = os.environ.get("COS_WORKER") or "", os.environ.get("COS_HEARTBEAT_DIR") or ""
if d and re.fullmatch(r"[a-z0-9-]+", name):
    try:
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, name), "w").close()
    except OSError:
        pass
