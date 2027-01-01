---
name: recall
description: "Use when the user asks what was done, decided or learned in past work and the answer lives in the project's durable artifacts: session files, specs, CLAUDE.md and memory notes. Triggers include \"how did we do X\", \"what did we decide about Y\", \"where's the spec for Z\", \"have we hit this before\", \"what changed last time\", \"recall\", \"find the session where\". Acts as a librarian: it points to the source artifact and exact section, it is not a memory store and it does not write."
---

# Recall — librarian over project artifacts

The artifacts hold the knowledge, not this skill. Find the right artifact and the right
section inside it, then read only that section.

## Continuity ladder — when NOT to use this skill
Cheapest rung that keeps the most context wins:
1. Owner session still LIVE → message it (SendMessage); it answers from cache. 2. Closed, last turn < 50 min → resume it (warm cache; chief: `spawn.sh --resume <uuid> --resume-prompt`).
3. Cold + session file whose Resume Here is newer than the last turn → read that file. 4. Cold + no such file → **session-generate** (haiku mining), then continue.
5. Only a fact or decision is needed → **recall** on the artifacts; no session at all.
This skill is rung 5 only — when the WORK must continue, climb back to rungs 1–4.

## Step 0: Resolve where artifacts live

```bash
eval "$(bash "${CLAUDE_PLUGIN_ROOT}/skills/session-start/scripts/locations.sh")"
echo "$REPO_ROOT | $SESSIONS_DIR | $SPECS_DIR | $MEMORY_DIR | $DECISIONS_DIRS | $LOC_SOURCE"
```

Order: `.agent-ops.json` (`sessionsDir`, `specsDir`, `memoryDir`) → `COS_*_DIR` in the agent-ops
config → an existing `_ai/sessions` / `_context` → `./sessions`, `./specs`. Details:
[locations](../session-start/references/locations.md). If `$SESSIONS_DIR` does not exist,
say so and search the conventional places as a best effort. `$MEMORY_DIR` is the memory
notes folder; empty means none is configured: skip that source, or use the folder the user names.

## First: a domain question goes to the domain skill

"Is X built", "how far did it get", "why is X still happening" in an area that has its own
skill is that skill's question. Invoke it with the Skill tool and read the `references/*.md`
it points at. A skill that names a reference is saying the reference is required.

This skill is for cross-cutting recall: "when did we decide X", "have we hit this
before", "what changed last time".

**A missing session file is not proof work is incomplete.** People ship faster than they log. Code on the
main development branch plus the user's word outrank session coverage: if git shows substantial built code,
lean "shipped". Say "not done" only when you can show the absence AND the user has not claimed it done; when
unsure, ask plainly instead of writing a skeptical correction.

**Before a domain task, sweep first.** Every note on the topic (full file list, no `head` cutoff), the prior
session files, and the user's matching skills and agents. Write the current state and open questions, then
start the work. Skipping the sweep is how settled facts get missed.

## Where knowledge lives (search in authority order)

0. **Decision records** in `$DECISIONS_DIRS` (colon-separated; `decisionsDirs` in `.agent-ops.json`, `COS_DECISIONS_DIRS` in the config, else `$COS_DIR/master-list`, `steering`, `teams`): the owner's decisions as minute ids (`*.minutes.md`), their verbatim words (steering files) and team RULES files. Search these FIRST for "did we decide / what did we agree / was this requested". Cite the minute id (`m<N>`) or steering item, then name the skill § that holds the rule today and read it there: the minute is evidence, the skill is the live rule. A choice about tests, proofs, prices or approvals is checked here before it is made.
1. **CLAUDE.md** (per repo): standing rules and architecture. Highest trust.
2. **Memory notes**: durable facts, gotchas, feedback.
3. **Specs** in `$SPECS_DIR`: designs and decisions. Demote anything marked `SUPERSEDED` or `PARKED`.
4. **Session files** in `$SESSIONS_DIR/*.md`: richest detail. Sections: `## Architecture Issues`,
   `## Lessons Learned`, `## User Steering & Corrections`, `## Next Steps`, `## Commit Log`.

A session file answers "what did this sitting do", never "what does the domain still
lack". It is the wrong artifact for an is-it-built question: a sitting that fixed the same
symptom by another route reads as "done". Confirm in code and the ticket before asserting.

Do not search source code or git for "what we decided or learned": the artifacts are for that.
Use code search only to confirm a pointer an artifact gave you.

## Procedure

1. **Identify intent and topic.** Turn the question into keywords and, if known, a topic tag.
2. **Scan, ranked by authority then recency.**
   `IFS=: read -r -a DEC <<<"$DECISIONS_DIRS"` (bash; the dirs can hold spaces), then
   `rg -l --hidden "<keywords>" "${DEC[@]}" "$SESSIONS_DIR" "$SPECS_DIR" "$REPO_ROOT/CLAUDE.md" "$MEMORY_DIR"` (drop `$MEMORY_DIR` and `DEC` when empty; `--hidden` reaches the KIV rows kept in `.<line>.json`).
   Session files are date-prefixed (`YYYY-MM-DD-[tag]-desc.md`); prefer recent ones.
   Frontmatter `topics:` and `tags:` are a strong signal.
3. **Open the matching section, not the whole file.** Jump to the `##` heading that fits:
   a past bug → `## Architecture Issues` or `## Lessons Learned`; a decision →
   `## User Steering & Corrections`.
4. **Check freshness.** A `resolved` Architecture Issue beats an older `investigating` note.
   The newer session wins on conflict.
5. **Report pointers, not a dump.** Give the answer, a `file:section` citation and a short
   snippet. Never paste whole files.
6. **"None exists" needs every place.** Say it only after every knowledge base of the business, the wiki index of the
   app and the spec of the feature were searched, and name them. When one was left out, say "not found in <places>".

## What this is not

- Not semantic search. It is deterministic text search over files: no index, never stale.
- Not a writer. Capture stays manual (`/agent-ops:session-update`, specs).
