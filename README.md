# smartlead-lean

**Let your AI agent work in Smartlead while reading about 28 times less.**

When Claude (or Codex, Cursor, any agent) works through Smartlead's API, it has to read every answer in full. The answers are big. Pulling up one campaign's settings and sending accounts returns about 175 KB of JSON, roughly 45,000 tokens, before the agent has done anything. Reading the latest 20 replies takes 21 calls and about 310 KB.

`sl` makes the same API calls and prints only what the agent needs: one short line per campaign, lead, reply or account. A small skill file tells Claude when and how to use it.

| Task | Raw API | `sl` | Smaller by |
|---|---:|---:|---:|
| List all campaigns | 24.9 KB | 1.2 KB | 21x |
| One campaign: settings, steps, sending accounts | 175.1 KB | 0.5 KB | 331x |
| 100 leads of a campaign | 129.0 KB | 10.8 KB | 12x |
| All sending accounts | 400.2 KB | 18.9 KB | 21x |
| Latest 20 replies with their text | 311.6 KB | 4.3 KB | 73x |
| **Seven everyday tasks together** | **1,044 KB (~267k tokens)** | **37 KB (~9.5k tokens)** | **28x** |

Measured on one live agency account, 14 December 2026 ([full table](bench/results-2026-12-14.md)). Your numbers depend on your account. Run `python3 bench/bench.py` to measure your own (add `--mcp` to include Smartlead's official MCP server): it is read-only and prints sizes only.

Fewer tokens means cheaper and faster runs. It also means the agent can hold a whole campaign review in one conversation without losing track.

*Unofficial. Not made or endorsed by Smartlead.*

## Compared with Smartlead's official MCP server

Smartlead's own server already returns compact rows for some tools, and that helps. On the same seven tasks it came to 732 KB with default options, and 237 KB with every compact option turned on. `sl` came to 39 KB. Its 225 tool descriptions also add about 332 KB for clients that load every tool up front. Details: [docs/FINDINGS.md](docs/FINDINGS.md). You can use both: `sl` for reading and checks, the official server for anything `sl` doesn't cover.

## Install

**Claude Code plugin** (recommended):

```
/plugin marketplace add DrMatrixx/smartlead-lean
/plugin install smartlead-lean@smartlead-lean
```

**Manual** (Claude Code without plugins, or Codex, Cursor and other shell agents):

```bash
git clone https://github.com/DrMatrixx/smartlead-lean && bash smartlead-lean/install.sh
```

For Codex or Cursor, also copy [AGENTS.md](AGENTS.md) into your project.

**Then save your API key** (Smartlead: Settings, then API key). Run this in your own terminal, never in the agent chat:

```bash
sl key
```

It asks for the key with hidden input and stores it in `~/.config/sl/key` with permissions only you can read. You can also set `SMARTLEAD_API_KEY`. Requires Python 3.8+, no other packages.

## What you can ask your agent

- "Which campaigns are active, and how are they doing?" → `sl campaigns`, `sl stats`
- "Show me replies from the last three days, skip the out-of-office ones." → `sl replies --since …`
- "Are any of these 400 emails already in a campaign or blocked?" → `sl where -f list.csv`, `sl blocked -f list.csv`
- "Import this file, then check every personalised field landed exactly." → `sl add … --yes`, then `sl verify`
- "How many sending accounts per tag are connected, and how much did they send today?" → `sl accounts --summary`
- "Show me the whole conversation with this lead." → `sl thread lead@company.com`

The full command list is in [skills/smartlead/SKILL.md](skills/smartlead/SKILL.md).

## Safe by default

- **Nothing changes by accident.** Adding, updating and removing leads and pausing a campaign print what would happen and stop. The agent must add `--yes`, and the skill tells it to do that only after you approve.
- **It cannot launch anything.** There is no start or resume command, and the raw write command refuses those requests. Sending stays your click in Smartlead.
- **Warnings before imports.** Adding leads to an active campaign prints a warning, because they start getting email in the next sending window.
- **Lists respected.** Imports keep Smartlead's global block list and unsubscribe list on, and skip people already in other campaigns unless you allow a recontact.
- **Your key stays yours.** It is sent only to Smartlead, in the `X-API-Key` header, never in a URL. `sl` never prints it. There is no telemetry.

## How it saves tokens

- Prints one tab-separated line per record and drops fields the agent rarely needs (SMTP settings, warm-up internals, empty values).
- Cuts long text to 160 characters unless the agent asks for `--full`.
- Turns email HTML into plain text, and cuts quoted history and signatures from replies.
- Checks a whole file of emails in one command instead of hundreds of agent turns.
- Caches slow-changing lists (campaigns, accounts, block list) for a few minutes.
- `verify` prints only the problems, so a clean import check is one line.

## Licence

MIT. Built by [Scooper AI](https://scooperai.com). Issues and pull requests are welcome.
