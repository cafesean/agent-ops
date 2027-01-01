# Plugin structure, hooks and release path

Back to [SKILL.md](../SKILL.md).

## Layout
```
<plugin-root>/
  .claude-plugin/plugin.json
  agents/<name>.md
  skills/<name>/SKILL.md
  skills/<name>/references/*.md
  skills/<name>/scripts/*
  hooks/hooks.json
  hooks/*.sh
```
A marketplace repo adds `.claude-plugin/marketplace.json` at its root; each entry's `source` points at a plugin
root (for example `./plugin`).

Claude Code discovers `agents/`, `skills/`, `commands/` and `hooks/hooks.json` at the plugin root by convention.
`plugin.json` path fields (`agents`, `skills`, `commands`, `hooks`) are only needed for non-default locations.

## plugin.json
```json
{
  "name": "<plugin-name>",
  "description": "<one line>",
  "version": "1.0.0",
  "author": { "name": "<author>" },
  "keywords": ["<word1>", "<word2>"]
}
```
`name` equals the plugin directory (or the marketplace entry name). `author` should match the marketplace owner;
a stray author from a copied template is a smell.

## hooks.json
Top-level object keyed by event name. Never a bare array.
```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Write|Edit",
        "hooks": [
          { "type": "command", "command": "bash \"${CLAUDE_PLUGIN_ROOT}/hooks/my-check.sh\"", "timeout": 10 }
        ]
      }
    ]
  }
}
```
Shapes that silently never fire (the loader ignores them, no error):
- a bare top-level array instead of `{ "hooks": { … } }`
- keys `event` / `toolNames`; the real keys are the event name and `matcher` (a regex string)
- an unsupported `type`; reimplement any LLM-judge intent as a command script that reads the hook JSON on
  stdin, inspects `tool_input`, and exits 2 to block (0 = allow; other non-zero = non-blocking error, reason on stderr)
- cwd-relative script paths; always `${CLAUDE_PLUGIN_ROOT}/hooks/<script>`

Register ONE command per event and run the hooks of that event inside it, one after the other (`hooks/run.py` reads
`hooks/table.json`); a new hook is a row in the table, never a new entry in `hooks.json`. A row carries a cheap look first
(a pattern on the input, a variable that says who it is for). Why: each registered hook is a process of its own, all start at
once, and on a busy machine they wait for each other past their time limits. A hook never works out shared state itself: one
background process writes it, the hooks read it. Two plugins that can be enabled together never register the same check.

Measure a hook on a busy machine against its timeout: a hook that is stopped lets the call pass and says nothing. Put the slow
check last, so that the fast ones have refused before it.

Copy a known-good hooks file from a working plugin rather than writing one from memory.

To prove a hook's additionalContext reached the model, read the transcript JSONL for an entry of type `attachment`
whose `attachment.type` is `hook_additional_context` and whose `attachment.content` holds your text. A `hook_success`
line only proves the hook ran.

A hook whose bypass is a marker the model types itself stops accidents only: document it as accident-only and put the hard control in the rule text. Never claim a hook enforces what the model can bypass.

## Cross-platform scripts
Hooks and bundled scripts run under bash on macOS, Linux, WSL and Git Bash on Windows.
- LF line endings (add `*.sh text eol=lf` to `.gitattributes`); tolerate CRLF when reading config.
- Resolve Python once: `python3` → `python` → `py -3`, verifying it is Python 3 (the Windows Store `python3`
  alias exists but fails). Put the detection in one sourced helper and call it everywhere.
- Avoid mac-only commands (`sed -i ''`, `stat -f`, `date -j`, `pbcopy`) unless a fallback exists. Do the work in
  Python when a portable shell form is awkward.
- Convert `C:\…` paths with `cygpath` / `wslpath` when present.
- Hooks must stay silent and exit 0 when an optional dependency is missing.

## Release path
1. Edit in the source git repo only. Never in `~/.claude/plugins/marketplaces/<mkt>/` (installer clone) or
   `~/.claude/plugins/cache/<mkt>/<name>/<version>/` (runtime copy): both are overwritten on install.
2. Bump `version` in `plugin.json` and in the plugin's `marketplace.json` entry together: patch for fixes, minor
   for new skills/agents. Touch only that entry's lines. See the `version-bump` skill.
3. Commit in the user's repo. Push only when the user asks.
4. Users run `/plugin marketplace update <mkt>` (pulls the clone), then `/plugin` (installs the new version into
   the cache), then `/reload-plugins`.

Gotcha: `/reload-plugins` never fetches. It only re-reads the local cache, so a pushed bump stays invisible
until the marketplace clone advances. Verify on disk: `ls ~/.claude/plugins/cache/<mkt>/<name>/` shows the new
version directory.

Gotcha: a long-running script (a KeepAlive LaunchAgent, a daemon loop) that resolves the newest installed cache
copy only at start keeps its start version until a restart, so an install never reaches it. Re-resolve the newest
copy at each loop and re-exec into it when it changed.

Before disabling an old plugin, list every hook registration in its newest installed version (event, matcher, script), map each to a hook in the new plugin, and re-run that diff right before the disable: hooks added to the old plugin meanwhile are otherwise lost.

Gotcha: hooks load once, at session start, from that session's installed plugin version; an install does not change
the hooks of running sessions. `/reload-plugins` gives a running session the newest plugin hooks; hooks from a settings file
stay as they were at its start until it is restarted, also when the file changed. Prove a hook change by the `hookCount` of the
next `stop_hook_summary` in the transcript. A feature that relies on a new or changed hook (a sender that stops using the old path,
a guard that now denies it) detects receivers still on the old hook: the new hook leaves a marker on every fire (pid,
version, time) and the old path stays for any receiver without a live marker. Test both cases.

## Cross-plugin references
- Reference another plugin's skill by its qualified name `<plugin>:<skill>`.
- Links into another plugin's files break silently on renames. Verify they resolve.
- Two installed plugins sharing a `name` across marketplaces: only one registers. Rename forks.
