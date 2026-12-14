---
name: smartlead
description: Token-lean way to read and change Smartlead (server.smartlead.ai) through the bundled `sl` command in Bash, instead of raw API JSON or calling MCP tools whose answers are large. Use it for ANY Smartlead work - campaigns, schedules, sequences, sending accounts and tags, campaign leads and custom fields, verifying imported fields, duplicate / already-contacted and block-list checks, adding/updating/removing leads, master-inbox replies and lead threads, analytics, clients. The user's own rules still decide WHAT may be done; this skill is HOW to call the API cheaply.
---

# Smartlead, lean (`sl`)

Smartlead's API returns very large JSON (a campaign's account list alone is ~190 KB, 100 leads ~270 KB, all accounts ~410 KB). `sl` makes the same calls and prints one short tab-separated line per record. Measured on a live account, Dec 2026:

| Task | Raw API | `sl` |
|---|---|---|
| campaign settings + steps + accounts | 178 KB | 0.5 KB |
| 100 leads | 272 KB | 10 KB |
| all sending accounts | 410 KB | 19 KB |
| all campaigns | 25 KB | 1.2 KB |

## Running it

The command is `sl` if `install.sh` put it on PATH. Otherwise run it from this skill's folder:

```bash
python3 "${CLAUDE_SKILL_DIR}/sl.py" <command>   # Windows: python
```

Below, `sl` means either form. Unofficial tool, not made by Smartlead.

**API key.** It is read from `$SMARTLEAD_API_KEY`, else `~/.config/sl/key`. If neither exists, never ask the user to paste the key into the chat. Ask them to run `sl key` (or `python3 "${CLAUDE_SKILL_DIR}/sl.py" key`) in their own terminal: it asks for the key with hidden input and saves it with mode 600. The key travels in the `X-API-Key` header and `sl` never prints it.

## Campaign references

A numeric id, an alias (`sl alias` lists them) or a unique piece of the name (`"q1-saas"`). Add one: `sl alias NAME <id|name>`. Campaigns are cached 10 min, accounts 10 min (`--fresh`), the block list 1 h, categories and clients 1 day.

## Reads

```bash
sl campaigns [-s ACTIVE|PAUSED|DRAFTED|COMPLETED|ARCHIVED] [-q text]   # id status client alias name
sl campaign MAIN [--bodies] [--accounts] [--full] [--json --fields a,b]  # status, schedule, limits, account count by tag, steps + {{vars}}
sl stats [MAIN] [--all]                     # leads, contacted, sent, replies, bounced, interested, completed, in progress, not started
sl daily MAIN [--days 14]
sl leads MAIN [--limit N] [-e a@x.com,b@y.com | -f file]                # email status category company field-names
sl leads MAIN -e a@x.com --fields email,first_name,Subject,Email_1 [--full]   # any lead field or custom field
sl where a@x.com … | -f file               # every campaign each email is in (+ last send date) and block-list hits
sl blocked a@x.com example.com -f file     # global block list check; prints only hits + RESULT
sl replies [MAIN] [--limit 20] [--unread] [--category interested] [--since 2026-12-10] [--auto] [--no-body]
sl thread lead@x.com [MAIN] [--chars 600 | --full]   # history with stats_id + message_id for replying
sl accounts [--summary] [--tag TAG] [-q domain]    # summary = per tag: accounts, connected, cap/day, sent today
sl clients
```

`replies` reads the master inbox (newest first), hides Out Of Office and bounces unless `--auto`, and fetches the latest reply text per row (one extra call each; `--no-body` skips it). `-f` takes emails from any text/CSV/JSON file.

## Verify (instead of reading leads back one by one)

```bash
sl verify MAIN batch.json
```

Compares each lead's `custom_fields` (or `custom_variables`) and core fields (first/last name, company, website, location…) exactly with what Smartlead stores. Prints only `MISSING` and `DIFF` (first differing character with context), then one `RESULT` line. Up to 60 emails are looked up one by one; more than that pages the whole campaign once.

## Writes (dry run unless `--yes`)

Add `--yes` only when the user (or the project's written authorisation) has approved that exact action.

```bash
sl add MAIN leads.json [--recontact] --yes   # 100 per call; warns if ACTIVE (= sends next window); block + unsubscribe lists always respected
sl set-fields MAIN fixes.json --yes          # merges custom_fields into existing leads, keeps the others; then sl verify
sl rm MAIN a@x.com --yes                     # removes leads from that campaign only
sl pause MAIN --yes
```

- Lead file: a JSON list (or `{"leads": [...]}`) of `{email, first_name, last_name, company_name, website, location, custom_fields:{Subject, Email_1, …}}`. Other keys are ignored.
- `add` keeps `ignore_duplicate_leads_in_other_campaign` false (skips people already in other campaigns). `--recontact` sets it true; run `sl where -f` first.
- There is **no start/resume** command, and `sl send` refuses `/status` with START/ACTIVE and `/resume`. Starting a campaign is the user's send button.
- Replying (`POST campaigns/{id}/reply-email-thread`) sends at once: draft it in chat, get the user's go, then `sl send POST campaigns/<id>/reply-email-thread @reply.json --yes` using the `stats_id` that `sl thread` prints.

## Anything else

```bash
sl get <path> k=v … [--fields a,b.c] [--chars 160] [--full]   # e.g. sl get campaigns/<id>/webhooks
sl send POST|PATCH|DELETE <path> '{json}' | @file.json --yes
```

`get` trims long strings to 160 chars and lists to 50, drops empty fields and passwords, and unwraps `data`. API reference: https://api.smartlead.ai/reference (v1, base `https://server.smartlead.ai/api/v1`, about 10 requests per 2 seconds; `sl` waits and retries on 429).

## Token habits

- Ask narrowly: `sl leads MAIN -e x@y.com --fields Email_2 --full`, not the whole campaign.
- Pipe to `cut -f`, `grep`, `sort | uniq -c`, `wc -l` (e.g. `sl leads MAIN | cut -f2 | sort | uniq -c`).
- Bulk checks: one `-f file` call, never a loop of single calls.

Code: `sl.py` next to this file (Python 3.8+, standard library only). Aliases live in `~/.config/sl/aliases.json`, caches in `~/.cache/sl`.
