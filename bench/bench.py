#!/usr/bin/env python3
"""Measure how much text an AI agent has to read for common Smartlead tasks:
the raw v1 API answer versus the `sl` command. Read-only. Prints sizes only:
no campaign names, emails or message text, so the table is safe to share.

    python3 bench/bench.py [--campaign ID] [--mcp] [--out results.md]

--mcp also runs each task through Smartlead's official MCP server
(https://mcp.smartlead.ai/mcp, same API key as a Bearer header), with its
default options and with its compact options (summary=true).
"""
import argparse, datetime, json, os, subprocess, sys

HERE = os.path.dirname(os.path.realpath(__file__))
SKILL = os.path.join(HERE, "..", "skills", "smartlead")
sys.path.insert(0, SKILL)
import sl  # noqa: E402

SL = [sys.executable, os.path.join(SKILL, "sl.py")]


def raw(*calls):
    """Total size of compact JSON for a list of (method, path, params, body) calls."""
    n = 0
    for c in calls:
        n += len(json.dumps(sl.call(*c), separators=(",", ":")).encode())
    return n


def lean(*args):
    r = subprocess.run(SL + list(args), capture_output=True, text=True)
    if r.returncode not in (0, 2):
        sys.exit("sl failed: " + " ".join(args) + "\n" + r.stderr[-400:])
    return len(r.stdout.encode())


MCP_URL = "https://mcp.smartlead.ai/mcp"


class MCP:
    """Minimal Streamable-HTTP MCP client: just enough to call read-only tools."""

    def __init__(self):
        self.sid, self.n = None, 0
        self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                "clientInfo": {"name": "smartlead-lean-bench", "version": sl.VERSION}})
        self.rpc("notifications/initialized", notify=True)

    def rpc(self, method, params=None, notify=False):
        import urllib.request
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notify:
            self.n += 1
            body["id"] = self.n
        h = {"Authorization": "Bearer " + sl.api_key(), "Content-Type": "application/json",
             "Accept": "application/json, text/event-stream",
             "User-Agent": "smartlead-lean-bench/" + sl.VERSION}  # default urllib agent gets 403
        if self.sid:
            h["Mcp-Session-Id"] = self.sid
        r = urllib.request.urlopen(urllib.request.Request(MCP_URL, json.dumps(body).encode(), h, method="POST"),
                                   context=sl.ctx(), timeout=120)
        self.sid = r.headers.get("Mcp-Session-Id") or self.sid
        raw = r.read().decode()
        if notify or not raw.strip():
            return None
        if "text/event-stream" in (r.headers.get("Content-Type") or ""):
            raw = [l[5:].strip() for l in raw.splitlines() if l.startswith("data:")][-1]
        msg = json.loads(raw)
        if "error" in msg:
            sys.exit("MCP error: " + json.dumps(msg["error"])[:300])
        return msg["result"]

    def size(self, name, args):
        res = self.rpc("tools/call", {"name": name, "arguments": args})
        return len("".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text").encode())

    def schema_size(self):
        out, cur = [], None
        while True:
            res = self.rpc("tools/list", {"cursor": cur} if cur else {})
            out += res["tools"]
            cur = res.get("nextCursor")
            if not cur:
                return len(out), len(json.dumps(out, separators=(",", ":")).encode())

    def accounts(self, summary):
        tot, off = 0, 0
        while True:
            a = {"limit": 100, "offset": off}
            if summary:
                a["summary"] = True
            res = self.rpc("tools/call", {"name": "get_email_accounts", "arguments": a})
            txt = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
            tot += len(txt.encode())
            rows = txt.count('"from_email"')
            if rows < 100:
                return tot
            off += 100


def all_accounts():
    out, off = [], 0
    while True:
        page = sl.call("GET", "email-accounts/", {"offset": off, "limit": 100})
        out += page
        if len(page) < 100:
            return out
        off += 100


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--campaign", type=int, help="campaign id to test (default: the one with most leads)")
    ap.add_argument("--mcp", action="store_true", help="also measure Smartlead's official MCP server")
    ap.add_argument("--out")
    a = ap.parse_args()

    camps = sl.call("GET", "campaigns")
    if a.campaign:
        c = a.campaign
    else:
        live = [x for x in camps if x.get("status") in ("ACTIVE", "PAUSED", "COMPLETED")] or camps
        best, c = -1, live[0]["id"]
        for x in live[:25]:
            t = sl.call("GET", f"campaigns/{x['id']}/leads", {"offset": 0, "limit": 1}).get("total_leads") or 0
            if int(t) > best:
                best, c = int(t), x["id"]
    c = str(c)
    rows = []
    m = MCP() if a.mcp else None

    def add(task, r, l, md=None, mc=None):
        rows.append((task, r, l, md, mc))
        print(f"  {task}: {r/1024:.1f} KB -> {l/1024:.1f} KB", file=sys.stderr)

    print("measuring (read-only)...", file=sys.stderr)
    ci = int(c)
    mm = (lambda *calls: sum(m.size(n, x) for n, x in calls)) if m else (lambda *calls: None)
    cl = len(camps)
    camp_pages = [("get_campaigns", {"limit": 100, "offset": o}) for o in range(0, max(cl, 1), 100)]
    v = mm(*camp_pages)
    add("List all campaigns", raw(("GET", "campaigns")), lean("campaigns"), v, v)
    add("One campaign: settings, steps, sending accounts",
        raw(("GET", f"campaigns/{c}"), ("GET", f"campaigns/{c}/sequences"), ("GET", f"campaigns/{c}/email-accounts")),
        lean("campaign", c),
        mm(("get_campaign_by_id", {"id": ci}), ("get_campaign_sequences", {"campaign_id": ci}),
           ("get_campaign_email_accounts", {"campaign_id": ci})),
        mm(("get_campaign_by_id", {"id": ci}), ("get_campaign_sequences", {"campaign_id": ci}),
           ("get_campaign_email_accounts", {"campaign_id": ci, "summary": True})))
    v = mm(("get_campaign_analytics", {"campaign_id": ci}))
    add("Campaign results", raw(("GET", f"campaigns/{c}/analytics")), lean("stats", c), v, v)
    v = mm(("get_campaign_leads", {"campaign_id": ci, "limit": 100}))
    add("100 leads of a campaign", raw(("GET", f"campaigns/{c}/leads", {"offset": 0, "limit": 100})),
        lean("leads", c, "--limit", "100"), v, v)
    acc = all_accounts()
    add("All sending accounts", len(json.dumps(acc, separators=(",", ":")).encode()), lean("accounts", "--fresh"),
        m.accounts(False) if m else None, m.accounts(True) if m else None)
    inbox = sl.call("POST", "master-inbox/inbox-replies", body={"offset": 0, "limit": 20}) or {}
    items = inbox.get("data", inbox) if isinstance(inbox, dict) else inbox
    if items:
        it = items[0]
        hist = ("GET", f"campaigns/{it['email_campaign_id']}/leads/{it['email_lead_id']}/message-history")
        r20 = len(json.dumps(inbox, separators=(",", ":")).encode())
        for x in items[:20]:
            r20 += raw(("GET", f"campaigns/{x['email_campaign_id']}/leads/{x['email_lead_id']}/message-history"))
        v = mm(("fetch_master_inbox_replies", {"limit": 20, "fetch_message_history": True}))
        add("Latest 20 replies with their text", r20, lean("replies", "--limit", "20", "--auto"), v, v)
        v = mm(("get_campaign_lead_message_history", {"campaign_id": int(it["email_campaign_id"]),
                                                       "lead_id": int(it["email_lead_id"])}))
        v2 = mm(("get_campaign_lead_message_history", {"campaign_id": int(it["email_campaign_id"]),
                                                        "lead_id": int(it["email_lead_id"]),
                                                        "show_plain_text_response": True}))
        add("One lead's whole conversation", raw(hist), lean("thread", it["lead_email"], str(it["email_campaign_id"])), v, v2)

    tr = sum(x[1] for x in rows)
    tl = sum(x[2] for x in rows)
    kb = lambda n: f"{n/1024:,.1f} KB"
    today = datetime.date.today().isoformat()
    md = [f"Smartlead API vs `sl`, measured {today} on one live account (read-only).",
          "Tokens are estimated at 4 bytes per token.", "",
          "| Task | Raw API | `sl` | Smaller by |", "|---|---:|---:|---:|"]
    for t, r, l, _, _ in rows:
        md.append(f"| {t} | {r/1024:,.1f} KB (~{r//4:,} tokens) | {l/1024:,.1f} KB (~{l//4:,} tokens) | {r/max(l,1):,.0f}x |")
    md.append(f"| **All of the above** | **{tr/1024:,.0f} KB (~{tr//4:,} tokens)** | **{tl/1024:,.1f} KB (~{tl//4:,} tokens)** | **{tr/max(tl,1):,.0f}x** |")
    if m:
        n, sb = m.schema_size()
        d = sum(x[3] for x in rows)
        k = sum(x[4] for x in rows)
        md += ["", "Smartlead's official MCP server on the same tasks (text the model reads; compact = summary or plain-text options where the tool has them):",
               "", "| Task | Raw API | MCP, defaults | MCP, compact | `sl` |", "|---|---:|---:|---:|---:|"]
        for t, r, l, x, y in rows:
            md.append(f"| {t} | {kb(r)} | {kb(x)} | {kb(y)} | {kb(l)} |")
        md.append(f"| **All of the above** | **{kb(tr)}** | **{kb(d)}** | **{kb(k)}** | **{kb(tl)}** |")
        md += ["", f"The server lists {n} tools; their descriptions come to {kb(sb)} (~{sb//4:,} tokens) for a client that loads them all."]
    text = "\n".join(md) + "\n"
    print(text)
    if a.out:
        open(a.out, "w").write(text)


if __name__ == "__main__":
    main()
