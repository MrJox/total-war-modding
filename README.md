# Total War modding marketplace

Claude Code marketplace with the **Total War Modding Toolkit**, the go-to plugin for agentic Total War modding. It is originally based on Total War: Attila / The Dawnless Days modding and carries Attila's complete skill set (packs and DB, Lua, campaign events, AI, battle terrain, crash dumps, engine patching, pack audits, save games, file formats, UI, Assembly Kit automation). The RPFM pack tooling works for any RPFM-supported Total War game, and the plugin documents how to extend the rest to other games.

```bash
claude plugin marketplace add MrJox/total-war-modding
claude plugin install total-war-modding@total-war-modding
```

When the plugin is enabled you are asked for the game folder, the RPFM folder and a few options; leave them blank to auto-detect. Start with the `total-war-modding` skill: it routes a symptom or task to the right skill. Details: [plugins/total-war-modding/README.md](plugins/total-war-modding/README.md).

Previously `attila-modding-marketplace` / `attila-toolkit`: migration steps are in the plugin README (GitHub redirects the old repository URL).
