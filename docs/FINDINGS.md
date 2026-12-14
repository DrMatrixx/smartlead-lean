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

## About the Claude connector

Smartlead now offers an official Claude connector (MCP). We have not measured it. If its tools return these API answers unchanged, the same sizes land in the model's context, plus the space the tool descriptions take. The fixes above would help the connector as much as any other client. We'd be glad to run the benchmark against it with the Smartlead team.
