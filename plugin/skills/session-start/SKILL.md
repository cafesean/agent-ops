---
name: session-start
description: Use when starting a development session that should be logged to a session file (YAML frontmatter, RAG-friendly sections, active-session tracker). Triggers include "start a session", "session start", "new session file", "log this session", "begin session for X", or the start of a task a worker will report on with /agent-ops:session-update.
---

# Session Start

Create a session file for the work about to begin and register it as active.
Sibling skills: `/agent-ops:session-update` (log progress, the end-of-task log),
`/agent-ops:session-end` (close), `/agent-ops:session-generate` (rebuild one after the fact).

## Step 0: Resolve locations

```bash
eval "$(bash "${CLAUDE_PLUGIN_ROOT}/skills/session-start/scripts/locations.sh")"
echo "$SESSIONS_DIR | $SPECS_DIR | $LOC_SOURCE"
```

The order of the places: [locations](references/locations.md). Missing config is no reason to stop, the defaults are
valid; `mkdir -p "$SESSIONS_DIR"` before writing.

## Step 1: Name the file

`YYYY-MM-DD-[tag]-description.md` inside `$SESSIONS_DIR`. The square brackets are literal.

Every session creates its own new file, a successor too: never append to another session's. Link the earlier file in frontmatter (`predecessor:`, `lane:`); the session name goes there too, not in the filename.

**A successor takes every open row over word for word,** because a retelling loses some. When a program has filled `## Carried over`, write the last cell of each row as you go; else copy the rows of their `Open now` there yourself, each with where it stands: open and what next, done with proof, dropped and by whose word.

- **tag** — short, stable kebab-case: project, repo, feature area or activity (`[web]`, `[api]`, `[billing]`, `[infra]`, `[research]`).
- **description** — at most 4 plain words, one topic, no `and`, no ticket ids, no status words.

| Bad | Good |
|---|---|
| `p12-export-simplified-tickets-filed-first-two-stories` | `export-build-started` |
| `export-feature-spec-session-and-csv-format-review` | `export-feature-spec-session` |

## Step 2: Write the skeleton

Use the frontmatter and sections in [file format](references/file-format.md) — the same
schema `session-update` maintains. Take goals from `$ARGUMENTS`; ask inline only if unclear.
Fill `branch`, `projects`, `apps_touched` from the repo.

Create it with `( set -C; cat > "$F" ) <<'E'`: that fails when the name is taken. Then pick another description, one
that says what is different. Similar work on one day gives similar names, and a file written over may be gone for good.

## Step 3: Register and confirm

1. **Append** the filename as a new line to `$CURRENT_SESSION` (create if absent; never overwrite — other sessions may be active).
2. Read the repo's `CLAUDE.md` (if present) and any spec in `$SPECS_DIR` relevant to the goal.
3. Confirm in one line: path written, and that `/agent-ops:session-update` logs progress.
