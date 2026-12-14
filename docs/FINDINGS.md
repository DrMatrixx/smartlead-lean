# What makes Smartlead's API expensive for AI agents

Notes from building `sl`, measured on one live agency account on 14 December 2026 (sizes are compact JSON; tokens estimated at 4 bytes each). Rerun [bench/bench.py](../bench/bench.py) on any account to check.

The API works well for code that knows exactly what it wants. An AI agent is different: it reads every byte the API returns, and that text fills its working memory and its bill. These are the places where that cost comes from, with a suggested fix for each.

## 1. Answers carry the whole object, with no way to ask for less

One campaign's settings, steps and sending accounts come to 175 KB (about 45,000 tokens). Most of that is the sending-account records, which include connection settings and warm-up details for every inbox. An agent checking "which inboxes send this campaign" needs a name, a tag and a status.

**Suggested fix:** a `fields=` parameter (for example `fields=from_email,tags,is_smtp_success`), or a `compact=true` mode on list endpoints.

## 2. The inbox list has no reply text

The master inbox returns who replied and when, but not what they said. Reading the latest 20 replies takes 21 calls and 312 KB, because each reply needs a call for the lead's full message history, which returns every message in the thread as HTML.

**Suggested fix:** include the latest reply as plain text (or its first 500 characters) in each inbox row.

## 3. Lead lists carry full email bodies

100 leads come to 129 KB, mostly because each lead brings every custom field, including personalised email bodies. The agent usually needs status, email and company.

**Suggested fix:** the same `fields=` parameter on `campaigns/{id}/leads`.

## 4. No bulk lookup by email

"Are any of these 400 people already in a campaign?" is one of the most common checks before an import. The lookup by email takes one address per call. With the rate limit of about 10 requests per 2 seconds, 400 addresses take well over a minute, and an agent calling a tool per address spends a turn on each.

**Suggested fix:** `POST /leads/lookup` with up to 500 emails, returning each one's campaigns, status and block-list state.

## 5. Email bodies come as HTML

Message history and sequence steps return HTML. Agents need the words, and markup roughly doubles the size.

**Suggested fix:** a `format=text` option.

## 6. The API key can travel in the URL

The API accepts the key as an `api_key` query parameter. URLs end up in logs, shell history and agent transcripts. The `X-API-Key` header works on the main API, and `sl` uses it.

**Suggested fix:** make the header the default in docs and examples.

## Smartlead's official MCP server (checked 15 December 2026)

Smartlead's own server (`https://mcp.smartlead.ai/mcp`, `smartlead-mcp-server` 1.1.0, 225 tools) has already fixed part of this. We ran the same tasks through it, read-only, on the same account:

| Task | Raw API | Official server, defaults | Official server, compact options | `sl` |
|---|---:|---:|---:|---:|
| List all campaigns | 24.9 KB | 3.4 KB | 3.4 KB | 1.2 KB |
| One campaign: settings, steps, sending accounts | 174.3 KB | 163.8 KB | 35.5 KB (`summary`) | 0.5 KB |
| Campaign results | 0.7 KB | 0.8 KB | 0.8 KB | 0.2 KB |
| 100 leads of a campaign | 265.6 KB | 27.6 KB | 27.6 KB | 10.0 KB |
| All sending accounts (342) | 440.4 KB | 422.5 KB, 4 calls | 56.9 KB (`summary`), 4 calls | 21.1 KB |
| Latest 20 replies with their text | 124.7 KB, 21 calls | 110.9 KB (`fetch_message_history`; without it, no reply text) | 110.9 KB | 4.4 KB |
| One lead's whole conversation | 3.1 KB | 3.1 KB | 1.7 KB (plain text) | 1.2 KB |
| **Together** | **1,034 KB** | **732 KB** | **237 KB** | **39 KB** |

Rerun it with `python3 bench/bench.py --mcp` ([our run](../bench/results-2026-12-15-mcp.md)). Sizes vary with the account and the day: the raw lead and reply sizes depend on how long the emails are.

What the server already does well: compact rows for campaigns and leads, `summary` and `fields` options for mailboxes, a plain-text option on message history, and one call (instead of 21) for replies with their history.

What is still costly:
- **The compact options are off by default.** An agent that doesn't know to ask for `summary` still gets 164 KB for one campaign and 423 KB for the account list.
- **Replies still have no text unless the whole history comes along.** The inbox rows carry 28 fields, but not what the person said. Asking for the history returns every message in every thread: 111 KB for 20 replies.
- **The tool list itself is large.** The 225 tool descriptions come to about 332 KB (roughly 85,000 tokens). Clients that load every tool up front pay this before the first question; clients that load tools on demand don't.
- **Still no bulk lookup by email.** `get_lead_by_email` takes one address per call.

Even with every compact option on, the same tasks are about 6 times larger than with `sl`. (One difference in method: `sl`'s campaign view counts sending accounts per tag, while the server lists each account; `sl campaign --accounts` also lists them.)

**Suggested fixes for the server:** make `summary` the default, add the latest reply as plain text to inbox rows, and add a bulk lookup by email. The API fixes above would carry these savings to every other client too.
