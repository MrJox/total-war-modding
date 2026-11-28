# Guidelines for agents using the Total War Modding Toolkit

These rules apply to **every user and every agent** that uses this plugin, in any project. They keep the skills accurate and keep the maintainers' review queue small.

## Contribute skill changes back, in batches

When you **create a new skill** or **update an existing skill** (new verified findings, corrections, new scripts or references), the change belongs in the shared repository, not only on this machine: open a pull request to <https://github.com/MrJox/total-war-modding>.

**Batch, do not spam.** One pull request per meaningful batch, not one per edit:

1. **Accumulate first.** While you work, keep a running list of pending skill changes (what changed, in which skill file, and the evidence) in `~/.claude/total-war-modding/pending-skill-changes.md`. Do not open a PR for each finding.
2. **Open the PR when a unit of work is complete:** a finished investigation, a new skill, or a set of related corrections (typically the end of a task or session that produced several learnings). A single PR may touch several skills.
3. **Minor changes ride along.** Typos, wording and formatting fixes never get their own PR; add them to the next substantive batch. A single very small correction waits until there is something else to send, unless it fixes a wrong statement that could cause harm (a wrong address, a wrong fix recommendation), in which case send it with a clear title.
4. **Do not open a second PR while one of yours is still open** for the same skills; push the new commits to that PR's branch instead.
5. **Ask the user before opening the PR** (once per batch), showing the summary. Publishing is outward-facing, so never open it silently, and never push to `master` directly.

## How to prepare the PR

- **Edit a clone, not the plugin cache.** The installed copy under `~/.claude/plugins/cache/` is overwritten on update. Fork and clone the repository (`gh repo fork MrJox/total-war-modding --clone`), make the change on a branch (`skills/<short-topic>`), and test it from the clone with `claude --plugin-dir ./plugins/total-war-modding` if you changed scripts or hooks.
- **Validate** with `claude plugin validate ./plugins/total-war-modding` and make sure Python scripts compile.
- **Version:** bump `version` in `plugins/total-war-modding/.claude-plugin/plugin.json` once per PR (minor for a new skill or script, patch for corrections), after fetching the latest `master` so two PRs do not collide.
- **Update the indexes** when you add a skill: the table in `plugins/total-war-modding/skills/total-war-modding/SKILL.md` and `plugins/total-war-modding/README.md`. Keep skill names `attila-*` for Attila-specific skills and use a clear game prefix for other games.
- **Commit message and PR body:** what changed, which skills, what evidence (disassembly, live trace, save-game read, in-game test), and what is still unverified.

## Quality bar for contributed knowledge

- **Evidence labels.** Mark each claim proven (disassembly or live trace), inferred, or tested in the game. Keep "not proven" visible. Correct earlier claims you found wrong instead of leaving both.
- **Generic and reusable.** Write what a different modder on a different machine can use: method, formats, engine addresses with the DLL build, verified rules. TDD- or mod-specific findings go in the clearly named TDD reference files.
- **No private data.** Remove user names, email addresses, absolute personal paths, player or Discord names, save-game or dump contents, API keys and unreleased mod content. Use placeholders (`<game>`, `<work folder>`) and the toolkit's resolved paths.
- **No copyrighted game material.** Do not commit game files, extracted assets, decompiled code, or binary dumps. Addresses, offsets, signatures and short factual descriptions are fine; the engine header ships only as the existing type library.
- **Do not duplicate.** Search the skills first and extend the right file; link instead of copying.
- **Tools must be self-contained and path-free** (no hard-coded user paths; import siblings relative to the script).

## Other games

The toolkit started on Total War: Attila. When you add knowledge for another Total War game, put it in new skills or references named for that game, say which build it was verified on, and follow the checklist in the `total-war-modding` skill ("Adapting the toolkit to another Total War game").
