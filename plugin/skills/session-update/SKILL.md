---
name: session-update
description: Use when the session file must be brought up to date, meaning at every 200k tokens of context, when a piece of work is finished, at the end of a session and whenever another session takes over. It is the log and the handover in one. Triggers include "session update", "update the session", "log progress", "handoff", "hand off this session", "prep for a new session", "continue in a new session", "summarise for the next session", "wind down".
model: sonnet
---

# Session Update

One file tells everything about a session: what happened, what was decided, and what is open now. It is always good enough for a stranger to go on from, so there is no separate handover. A session can end or crash at any moment.

**Who reads it:** the next session has this file and nothing else. It writes down what it had to look up or ask because you left it out, and the user reads that beside the name of your session. What is missing here the user has to say again. A file can pass every check and still fail: one named all its parts and left out what the user had said last, and the user found it by asking.

**When:** at every 200k tokens of context, when a piece of work is finished, and at the end. Run this command; do not write your own version of it from memory.

**Two calls, not ten.** Every call reads the whole context again; in a full session that is the cost, not the writing. Call one gathers the facts, call two writes everything of sections 2 to 5 at once, by one script. Nothing in between, and no second look at what you just wrote beyond the check in that same script.

## 1. Call one: the facts
```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/session-update/scripts/facts.sh" <each repository or worktree you worked in>
```
It prints your session file with its headings, the lines the user typed since the last update, the state of git and what still runs. The file is the one THIS session created. None: run `/agent-ops:session-start` first, with `session: <session name>` in the frontmatter. A file of an earlier session is read, never written to. No frontmatter: add it ([file format](../session-start/references/file-format.md)).

Call two writes what only you know: the reasons, what did not work, what was turned down, what is open.

## 2. What happened (append)
`### Update — YYYY-MM-DD HH:MM`: what changed and why, how the cause was found, what did not work, commits, files, commands with their results. Exact names and errors. Earlier blocks are never rewritten. Formats: [update format](references/update-format.md).

## 3. What stands (refresh)
- **Decisions:** each with its reason and what was turned down.
- **User Steering:** every line the user typed that asks, decides or corrects, in the user's exact words with the time, and what became of it. Take them from call one, never from memory.
- **Lessons Learned**, and the other sections of the update format that apply.

## 4. Open now (replace each time)
One section, at the end of the file, always true at this moment. Take git and the processes from call one.

```markdown
## Open now — Resume Here

**Home of this work (source of truth)**: the one page with plan, state and tracker, each linked; brought up to date today, or what is missing in it
**What the user wants to have at the end**: one or two sentences, in the user's words where possible
**Location / branch**: path, repository, branch, last commit, ahead or behind
**Uncommitted**: each file and why, or `none (clean tree)`
**Run and test it**: the command, the address, the login by name, how it is seen to work
**Open tasks**: each with its state and next step; what was promised, by when
**The last talk**: the user's last topics, questions and ideas too, each with the answer you gave or `not answered yet`
**Asks / steering**: open questions with who has to answer; what the user said that is not done yet
**Waiting**: who waits for this session, and on whom it waits; open escalations
**Still running**: helpers, servers, timers and watches, each with how to stop it, or `none (all stopped)`
**Layers**: guides and pages read at the start, and any that this session changed
**Lessons**: one line each, or `none (nothing new)`
```
`none` stands with its reason. No secrets: the name of the key and where it lies.

**Check it before you write,** as the one who has to go on with it: what did you and the user talk about last, and did the user get an answer? Would you have to ask the user anything? Then it is not finished.

## 5. Frontmatter
`last_updated`, new `commits`, `tags`, `status` (`in-progress` while something is open).

## 6. At the end of the session
- **Lessons are weighed, not filed.** Did a guide let a mistake happen? Then propose how that guide gets better as a whole: clearer, a better example, a program in its place, or something taken out. Write it to `$COS_DIR/skill-proposals/` (else a `skill-proposals/` folder beside the session files); the owner of the guide decides. Nothing learned is a normal end.
- Stop what you started, then tell the user in two lines: what is done, what is open.
