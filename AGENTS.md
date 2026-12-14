# Smartlead (for Codex, Cursor and other agents that run shell commands)

Copy this section into your project's AGENTS.md after running `install.sh`.

For any Smartlead work, use the `sl` command in the shell instead of raw API calls. It prints one short tab-separated line per record. The full command list is in `~/.claude/skills/smartlead/SKILL.md` (or run `sl -h`).

- Writes (`add`, `set-fields`, `rm`, `pause`, `send`) are dry runs unless `--yes` is given. Add `--yes` only after the user approves that exact action.
- `sl` cannot start or resume a campaign. Starting stays the user's click in Smartlead.
- Never ask for the API key in chat. The user runs `sl key` in their own terminal.
