---
name: session-end
description: Use when wrapping up a development session — appends a closing summary (git, todos, accomplishments, problems, lessons, what is unfinished), folds durable lessons into CLAUDE.md, marks the file completed and removes it from the active-session tracker. Triggers include "end session", "session end", "close the session", "wrap up", "we're done for today".
---

# Session End

Close the active session file so another developer or agent can understand everything that
happened without reading it top to bottom.

**Every finished task updates skills.** A session file is a log; the next session loads skills, not logs. Run
the wind-down step below for every learning (root cause, gotcha, proof recipe, dead end). Never judge a learning
too small. Name the proposal files in the closing line.

## Step 0: Resolve locations

```bash
eval "$(bash "${CLAUDE_PLUGIN_ROOT}/skills/session-start/scripts/locations.sh")"
echo "$SESSIONS_DIR | $SPECS_DIR | $LOC_SOURCE"
```

Order: `.agent-ops.json` → `COS_SESSIONS_DIR`/`COS_SPECS_DIR` in the agent-ops config →
`./sessions`, `./specs`. Details: [locations](../session-start/references/locations.md).

## Step 1: Find the session

Read `$CURRENT_SESSION`. Match the `[tag]` to the current work or `$ARGUMENTS`; ambiguous →
list and ask inline. No tracker or no active session → say there is nothing to end and
suggest `/agent-ops:session-start`. Stop.

## Step 2: Append the closing summary

`## Session Summary` with:

- Duration (first update to now, from real timestamps)
- **Git**: files added/modified/deleted with change type, commits made, final `git status`
- **Todos**: completed vs remaining, both listed
- Accomplishments and features implemented
- Problems hit and their solutions; breaking changes and important findings
- Dependencies and configuration changed; deployment steps taken
- Lessons learned (format: [update format](../session-update/references/update-format.md))
- What was not completed, and tips for whoever picks it up

## Step 3: Propagate durable knowledge

- Run the wind-down step below for each durable lesson (placement checks: `agent-ops:plugin-authoring` § Placement gate);
  the repo's `CLAUDE.md` only for a rule every session needs before its first tool call.
- Refresh `## Context Documents` with the files that would get a new agent up to speed fastest.

## Step 3b: Wind-down step, propose lessons

Run once per wind-down, in your own context, after the session log. No subagent starts.

1. List this session's lessons; drop any a skill principle already decides. A lesson left only in a Next Steps
   or Resume block is never filed.
2. Write one file per remaining lesson into `$COS_DIR/skill-proposals/` (`echo $COS_DIR` first; if unset, a
   `skill-proposals/` folder beside the session files), named `<YYYY-MM-DD>-<HHMM>-<session>-<slug>.md` (`<session>` = this session's task or short name):
   ```markdown
   # <slug>
   lesson: <one line>
   evidence: <commit or file:line; else an error text or transcript fact>
   owner: <plugin:skill § section> - <org/repo>:<path in repo>
   proposed text: |
     <the instruction in its shortest wording; placeholders for hosts, ids and secrets; no dates, quotes or incident story>
   ```
3. Idempotent: a lesson whose slug already has a file from this session writes none, so `session-update` and `session-end` called in
   one wind-down give the same files. Print one line per file.
4. Receipt, appended to the task file Reports: `refs: proposed <N> (<files>)`, or `refs: none (<why>)` and no file.

When `dev-workflow:skill` is installed, run its propose mode instead; the format is the same. A session never
edits a skill file itself: the file is placed by whoever owns the plugin.

## Step 4: Close the tracker

- Frontmatter: `status: completed` (or `blocked` / `paused`), refresh `last_updated`.
- Remove **only this session's line** from `$CURRENT_SESSION`; never clear the file.

## Step 5: Confirm

One line: path closed and final status.
