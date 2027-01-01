---
name: plugin-authoring
description: Use when creating or improving Claude Code plugin agents, skills, hooks or plugin structure, or auditing a plugin before release. Also use when the user mentions "write agent", "write skill", "agent description", "skill description", "trigger phrases", "plugin structure", "agent examples", "SKILL.md" or "check my plugin".
---

# Plugin Authoring

How to write Claude Code agents, skills and plugin layouts that trigger reliably, load lean and ship cleanly.
Default action for a bare invocation: run the checker on the plugin in the current repo, then fix what it reports.

```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/plugin-authoring/scripts/check-plugin.sh" <plugin-dir> [<marketplace-root>]
```
Read-only. Prints `PASS` / `WARN` / `FAIL` lines, exits 1 on any FAIL. Checks manifests, version drift with
`marketplace.json`, frontmatter `name` vs file/dir, `model:` values, description length and quoting,
`hooks.json` shape, cwd-relative script paths and CRLF line ends.

## Skill structure and rule placement (read before writing any rule)

A skill's SKILL.md and its general references hold **universal rules only**: rules true for every case the
skill covers.

- Anything specific to one customer, brand, campaign, creator, ad or content type, product or run goes in **its own
  reference file for that type** (for example `references/styles/<type>.md`, `references/<case>.md`), loaded only
  when that case applies. The generic file points to the folder, never to one case.
- No brand names, campaign examples or one run's style in the generic files. One run's lesson splits in two: the
  general rule (no names) goes in the generic file; the specific detail goes in the type file.
- There will be many types to handle. A generic file that grows type-specific rules breaks every other type.

Three layers, the same in every system:

| Layer | Holds | Platform example | Content example |
|---|---|---|---|
| Skill (SKILL.md + general refs) | universal rules | `myplugin:agents` | `myplugin:video-production` |
| Type reference (`references/<type>.md`) | how one module or type works or is configured differently, on a shared core | `agents` → `references/execution.md`, roles | `styles/product-reel.md` |
| Context / instance notes | one specific case's detail, captured as it happens | the docs folder of the project, specs and wiki | per-ad notes, per-product notes |

Every skill update feeds all three: the general rule up, the type detail into its reference, the case
detail into context.

### Placement gate

Before adding or changing any rule, check in order: (0) does a principle already decide it? then reject it as
covered; (1) which ONE skill owns the work the rule governs? (2) is the topic already there? edit it, never
append a second version; (3) universal (SKILL.md) or type-specific (`references/<type>.md`)? (4) must every session
know it before its first tool call? only then CLAUDE.md, else the skill; (5) instruction, not history: no dates,
quotes or incident story; (6) shortest text that changes behaviour; (7) grep the plugin for the old behaviour and
rewrite every line that states it. When the `develop` plugin is installed, its skill guide holds the full gate, the repo map and
the proposal flow; this paragraph is enough without it.

## Rule zero: no hosts, no secrets in a plugin
Plugin repos are shared git repos. Anything in an agent, skill or reference file is published to every reader,
permanently, through git history. Never write IPs, hostnames, app domains, SSH users, key file names, account or
resource ids, tokens (not even a prefix), emails, phone numbers or personal checkout paths. Write a named
placeholder (`<host-ip>`, `<user>`, `<repo-root>`, `<token>`) plus a pointer to where the real value lives
(an inventory file, a secrets vault, an env var name). A secret that reached a commit is compromised: tell the
user to rotate it, then scrub. Never silently delete. Before committing, grep touched files for IPv4 literals,
`@` addresses and long high-entropy strings. Placeholder table and grep: read `references/no-secrets.md`.

## Agents (`agents/<name>.md`)
- Frontmatter: `name` (kebab-case, equals the file name), `description`, optional `model` (`opus` / `sonnet` /
  `haiku`, never `default`), optional `color`.
- The description decides when the agent fires: one broad domain sentence, one sentence of specialisations,
  then 3-7 `<example>` blocks with diverse task types.
- The agent holds WHAT and WHEN (workflow, decisions, context-loading order). The HOW (templates, checklists)
  lives in skills the agent invokes.
- What a role must do in every turn stands in its agent file, in the owner's words, with one example of the wrong and the right way. A reference beside it holds forms and commands only, and what must never happen is held by the command itself. A sentence that stands only in the reference is read once and then lost.

Templates, the system-prompt skeleton and the agent checklist: read `references/agents-and-skills.md`.

## Skills (`skills/<name>/SKILL.md`)
- Frontmatter `name` equals the directory name. Description = "Use when <work context>. Also use when the user
  mentions "<t1>", "<t2>" …" with 4-8 trigger phrases, technical and casual.
- State the default action for a bare invocation in both the description and the body.
- Imperative voice, code over prose, copy-pasteable examples, full paths from the repo root.
- Bundled scripts are always invoked as `${CLAUDE_PLUGIN_ROOT}/skills/<skill>/scripts/<file>`, never cwd-relative.
- Name by action (`verb-noun`): `create-specs`, `address-feedback`. Name for the actor that runs the skill.

### Keep SKILL.md lean
SKILL.md loads whole on every trigger. Keep it under 500 lines (ideally under ~18,000 chars). Move detail,
trap catalogues and long procedures to `references/*.md` and leave a 1-3 line pointer saying what the file
covers and when to read it. `description` must stay at or under 1,536 chars; quote it when it contains `": "`.

Skill template, naming and grouping rules, duplication checks: read `references/agents-and-skills.md`.

## Plugin structure
```
<plugin-root>/
  .claude-plugin/plugin.json   # name, description, version, author, keywords
  agents/<name>.md             # auto-discovered, no manifest field needed
  skills/<name>/SKILL.md       # auto-discovered
  skills/<name>/references/    # on-demand detail
  skills/<name>/scripts/       # bundled scripts
  hooks/hooks.json             # optional; object keyed by event name
```
`agents/`, `skills/`, `commands/` and `hooks/hooks.json` at the plugin root are found by convention. Add a
manifest path field only for a non-default location.

A plugin is pure text (prompts, references, scripts). Never run `npm install` or `pip install` inside a plugin folder: a skill that needs dependencies installs them under `~/.cache/<plugin>/<skill>/` and runs from there. Why: installs update the plugin tree, and a dependency folder inside it gets copied, synced and scanned with every install.

Hook schema, the anti-patterns that silently never fire, and cross-platform script rules: read
`references/structure-and-hooks.md`.

## Where to edit, and how a change reaches users
Edit only the plugin's source git repo. Never edit `~/.claude/plugins/marketplaces/…` or
`~/.claude/plugins/cache/…`: the installer overwrites both, and edits there are lost. After a content change:
bump the version in `plugin.json` and the plugin's `marketplace.json` entry together (use the `version-bump`
skill), commit, and let the user push. (When the user's standing rule says plugin edits land at once, bump → commit → push right after the edit; see `version-bump` § Push.) Users then run `/plugin marketplace update <marketplace>`,
`/plugin` to install, `/reload-plugins` to activate. Reload alone never fetches.

Skills live in plugins only. A project-local `.claude/skills/<name>` overrides the plugin skill of the same name for `/<name>`, so an old local copy silently replaces the maintained one; a local copy may only be a pointer stub that names the plugin skill.

Full release path and the stale-cache gotcha: read `references/structure-and-hooks.md` § Release path.

## Verify after writing (mandatory)
Re-read the source material (session file, code, error logs) and check the new text against it. First drafts
miss edge cases. Run the checker. For a public repo, grep the touched files for every term on your private deny list. Then run the audit and verification checklists in
`references/verification.md`.

- **Audit with hidden files:** `rg --hidden -g '!.git' <term> <repo>`. Plain rg skips `.claude-plugin/` and other dot-directories, so manifest hits go missing and the count reads clean.
- **Delegating a plugin edit:** a skill/doc text edit, version bump or commit of a known change goes to a
  `sonnet` subagent with an exact spec, never `opus`.
- **Plugin scope:** keep plugins enabled at user scope; trim a folder by disabling only
  (`"enabledPlugins": {"<plugin>@<mkt>": false}` in that folder's `.claude/settings.local.json`). Removing a
  plugin from user scope silently drops it in sub-repo sessions.
  - A per-launch trim: `--settings` with enabledPlugins false does not override user scope. Launch with
    `--setting-sources project,local --settings <copy of the user settings with the off plugins false>`, and
    prove it from the session's init event (plugin and skill counts).

## Subagents inside a skill
A skill that spawns subagents must use the native Agent tool (explicit `subagent_type`), never shell-out
(`claude -p`, background `claude` sessions). Shell spawning is only for a deliberate standalone session that a
human picks up.
