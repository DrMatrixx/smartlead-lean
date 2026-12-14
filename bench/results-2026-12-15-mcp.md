Smartlead API vs `sl`, measured 2026-12-15 on one live account (read-only).
Tokens are estimated at 4 bytes per token.

| Task | Raw API | `sl` | Smaller by |
|---|---:|---:|---:|
| List all campaigns | 24.9 KB (~6,371 tokens) | 1.2 KB (~299 tokens) | 21x |
| One campaign: settings, steps, sending accounts | 174.3 KB (~44,622 tokens) | 0.5 KB (~129 tokens) | 345x |
| Campaign results | 0.7 KB (~190 tokens) | 0.2 KB (~49 tokens) | 4x |
| 100 leads of a campaign | 265.6 KB (~68,005 tokens) | 10.0 KB (~2,564 tokens) | 27x |
| All sending accounts | 440.4 KB (~112,750 tokens) | 21.1 KB (~5,395 tokens) | 21x |
| Latest 20 replies with their text | 124.7 KB (~31,911 tokens) | 4.4 KB (~1,128 tokens) | 28x |
| One lead's whole conversation | 3.1 KB (~783 tokens) | 1.2 KB (~312 tokens) | 3x |
| **All of the above** | **1,034 KB (~264,635 tokens)** | **38.6 KB (~9,879 tokens)** | **27x** |

Smartlead's official MCP server on the same tasks (text the model reads; compact = summary or plain-text options where the tool has them):

| Task | Raw API | MCP, defaults | MCP, compact | `sl` |
|---|---:|---:|---:|---:|
| List all campaigns | 24.9 KB | 3.4 KB | 3.4 KB | 1.2 KB |
| One campaign: settings, steps, sending accounts | 174.3 KB | 163.8 KB | 35.5 KB | 0.5 KB |
| Campaign results | 0.7 KB | 0.8 KB | 0.8 KB | 0.2 KB |
| 100 leads of a campaign | 265.6 KB | 27.6 KB | 27.6 KB | 10.0 KB |
| All sending accounts | 440.4 KB | 422.5 KB | 56.9 KB | 21.1 KB |
| Latest 20 replies with their text | 124.7 KB | 110.9 KB | 110.9 KB | 4.4 KB |
| One lead's whole conversation | 3.1 KB | 3.1 KB | 1.7 KB | 1.2 KB |
| **All of the above** | **1,033.7 KB** | **732.0 KB** | **236.7 KB** | **38.6 KB** |

The server lists 225 tools; their descriptions come to 331.6 KB (~84,900 tokens) for a client that loads them all.
