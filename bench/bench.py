#!/usr/bin/env python3
"""Measure how much text an AI agent has to read for common Smartlead tasks:
the raw v1 API answer versus the `sl` command. Read-only. Prints sizes only:
no campaign names, emails or message text, so the table is safe to share.

    python3 bench/bench.py [--campaign ID] [--out results.md]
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

    def add(task, r, l):
        rows.append((task, r, l))
        print(f"  {task}: {r/1024:.1f} KB -> {l/1024:.1f} KB", file=sys.stderr)

    print("measuring (read-only)...", file=sys.stderr)
    add("List all campaigns", raw(("GET", "campaigns")), lean("campaigns"))
    add("One campaign: settings, steps, sending accounts",
        raw(("GET", f"campaigns/{c}"), ("GET", f"campaigns/{c}/sequences"), ("GET", f"campaigns/{c}/email-accounts")),
        lean("campaign", c))
    add("Campaign results", raw(("GET", f"campaigns/{c}/analytics")), lean("stats", c))
    add("100 leads of a campaign", raw(("GET", f"campaigns/{c}/leads", {"offset": 0, "limit": 100})),
        lean("leads", c, "--limit", "100"))
    acc = all_accounts()
    add("All sending accounts", len(json.dumps(acc, separators=(",", ":")).encode()), lean("accounts", "--fresh"))
    inbox = sl.call("POST", "master-inbox/inbox-replies", body={"offset": 0, "limit": 20}) or {}
    items = inbox.get("data", inbox) if isinstance(inbox, dict) else inbox
    if items:
        it = items[0]
        hist = ("GET", f"campaigns/{it['email_campaign_id']}/leads/{it['email_lead_id']}/message-history")
        r20 = len(json.dumps(inbox, separators=(",", ":")).encode())
        for x in items[:20]:
            r20 += raw(("GET", f"campaigns/{x['email_campaign_id']}/leads/{x['email_lead_id']}/message-history"))
        add("Latest 20 replies with their text", r20, lean("replies", "--limit", "20", "--auto"))
        add("One lead's whole conversation", raw(hist), lean("thread", it["lead_email"], str(it["email_campaign_id"])))

    tr = sum(r for _, r, _ in rows)
    tl = sum(l for _, _, l in rows)
    today = datetime.date.today().isoformat()
    md = [f"Smartlead API vs `sl`, measured {today} on one live account (read-only).",
          "Tokens are estimated at 4 bytes per token.", "",
          "| Task | Raw API | `sl` | Smaller by |", "|---|---:|---:|---:|"]
    for t, r, l in rows:
        md.append(f"| {t} | {r/1024:,.1f} KB (~{r//4:,} tokens) | {l/1024:,.1f} KB (~{l//4:,} tokens) | {r/max(l,1):,.0f}x |")
    md.append(f"| **All of the above** | **{tr/1024:,.0f} KB (~{tr//4:,} tokens)** | **{tl/1024:,.1f} KB (~{tl//4:,} tokens)** | **{tr/max(tl,1):,.0f}x** |")
    text = "\n".join(md) + "\n"
    print(text)
    if a.out:
        open(a.out, "w").write(text)


if __name__ == "__main__":
    main()
