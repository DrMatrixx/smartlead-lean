#!/usr/bin/env python3
"""sl: a token-lean Smartlead v1 API client for AI agents (Claude Code, Codex, Cursor...).

Unofficial; not affiliated with Smartlead. MIT licence. https://github.com/DrMatrixx/smartlead-lean

Compact tab-separated output instead of raw JSON. See SKILL.md next to this file.
The key goes in the X-API-Key header and is never printed.
"""
import argparse, json, os, re, ssl, sys, time, urllib.error, urllib.parse, urllib.request
from html import unescape

BASE = "https://server.smartlead.ai/api/v1"
HERE = os.path.dirname(os.path.realpath(__file__))
VERSION = "1.0.0"
CONF = os.path.expanduser("~/.config/sl")
ALIASES = os.path.join(CONF, "aliases.json")
CACHE = os.path.expanduser("~/.cache/sl")
KEY_FILES = ["~/.config/sl/key"]
TRUNC = 160
CORE = ["first_name", "last_name", "company_name", "website", "location", "phone_number", "linkedin_profile"]


# ---------------------------------------------------------------- plumbing
def die(msg, code=1):
    print("ERR " + msg, file=sys.stderr)
    sys.exit(code)


def api_key():
    k = os.environ.get("SMARTLEAD_API_KEY")
    for f in KEY_FILES:
        if k:
            break
        p = os.path.expanduser(f)
        if os.path.exists(p):
            txt = open(p).read()
            m = re.search(r"^\s*SMARTLEAD_API_KEY\s*=\s*['\"]?([^'\"\s]+)", txt, re.M)
            k = m.group(1) if m else (txt.strip() or None)
    if not k:
        die("no key: run `sl key` (the user types it in their own terminal) or set SMARTLEAD_API_KEY")
    return k


_CTX = None


def ctx():
    global _CTX
    if _CTX is None:
        try:
            _CTX = ssl.create_default_context(cafile="/etc/ssl/cert.pem")
        except Exception:
            _CTX = ssl.create_default_context()
    return _CTX


def call(method, path, params=None, body=None, retries=4):
    q = {k: v for k, v in (params or {}).items() if v is not None}
    url = f"{BASE}/{path.lstrip('/')}" + (f"?{urllib.parse.urlencode(q, doseq=True)}" if q else "")
    data = json.dumps(body).encode() if body is not None else None
    hdr = {"User-Agent": "smartlead-lean/" + VERSION + " (+https://github.com/DrMatrixx/smartlead-lean)",
           "Accept": "application/json", "X-API-Key": api_key()}  # header, so the key never sits in a URL
    if data is not None:
        hdr["Content-Type"] = "application/json"
    for i in range(retries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, data=data, headers=hdr, method=method),
                                       context=ctx(), timeout=90)
            raw = r.read()
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            if e.code == 429 and i < retries - 1:
                time.sleep(2 * (i + 1))
                continue
            msg = e.read()[:300].decode(errors="replace")
            die(f"HTTP {e.code} {method} /{path.lstrip('/')}: {msg}")  # never print the URL (key)
        except urllib.error.URLError as e:
            if i < retries - 1:
                time.sleep(1)
                continue
            die(f"network: {getattr(e, 'reason', 'error')}")


def short(s, n=TRUNC):
    if s is None:
        return ""
    s = re.sub(r"\s+", " ", str(s)).strip()
    return s if n <= 0 or len(s) <= n else s[: n - 1] + "…"


def html_to_text(h):
    if not h:
        return ""
    h = re.sub(r"(?is)<(script|style).*?</\1>", "", h)
    h = re.sub(r"(?is)<blockquote.*?</blockquote>", "", h)
    h = re.sub(r'(?is)<div class="gmail_quote.*', "", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</div>", "\n", h)
    return unescape(re.sub(r"<[^>]+>", "", h))


def strip_quoted(t):
    out = []
    for ln in t.splitlines():
        if re.match(r"\s*>", ln):
            continue
        if re.match(r"\s*(_{5,}|--\s*$|On .{5,160} wrote:|-{2,} ?Original Message|From: .+@|Sent from my )", ln):
            break
        out.append(ln)
    return "\n".join(out).strip()


def row(*cols):
    print("\t".join("" if c is None else str(c) for c in cols))


def dig(o, path):
    for p in path.split("."):
        if isinstance(o, dict):
            o = o.get(p)
        elif isinstance(o, list) and p.isdigit() and int(p) < len(o):
            o = o[int(p)]
        else:
            return None
    return o


def trim(o, n=TRUNC):
    if isinstance(o, str):
        return short(o, n)
    if isinstance(o, list):
        t = [trim(x, n) for x in o[:50]]
        return t + ([f"…+{len(o) - 50} more"] if len(o) > 50 else [])
    if isinstance(o, dict):
        return {k: trim(v, n) for k, v in o.items() if v not in (None, "", [], {}) and k not in ("password", "imap_password")}
    return o


def emit_json(obj, fields=None):
    if fields:
        keep = fields.split(",")
        pick = lambda o: {k: dig(o, k) for k in keep}
        obj = [pick(o) for o in obj] if isinstance(obj, list) else pick(obj)
    print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def cached(name, ttl, fn, fresh=False):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, name + ".json")
    if not fresh and os.path.exists(p) and time.time() - os.path.getmtime(p) < ttl:
        return json.load(open(p))
    v = fn()
    json.dump(v, open(p, "w"))
    return v


def day(ts):
    return (ts or "")[:16].replace("T", " ")


# ---------------------------------------------------------------- campaigns
def load_aliases():
    try:
        return json.load(open(ALIASES))
    except Exception:
        return {}


def all_campaigns(fresh=False):
    return cached("campaigns", 600, lambda: [
        {"id": c["id"], "name": c["name"], "status": c.get("status"), "client_id": c.get("client_id")}
        for c in call("GET", "campaigns")], fresh)


def clients():
    return {str(c["id"]): c["name"] for c in cached("clients", 86400, lambda: call("GET", "client/"))}


def cid(ref):
    if str(ref).isdigit():
        return int(ref)
    for k, v in load_aliases().items():
        if k.lower() == ref.lower():
            return int(v)
    hits = [c for c in all_campaigns() if ref.lower() in c["name"].lower()]
    if len(hits) == 1:
        return hits[0]["id"]
    if not hits:
        die(f"no campaign matches '{ref}'")
    die(f"'{ref}' is ambiguous:\n" + "\n".join(f"  {c['id']}  {c['name']}" for c in hits[:15]))


def cname(c):
    return next((x["name"] for x in all_campaigns() if x["id"] == c), str(c))


def cmd_campaigns(a):
    rev = {int(v): k for k, v in load_aliases().items()}
    cl = clients()
    for c in all_campaigns(fresh=True):
        if a.status and (c["status"] or "").lower() != a.status.lower():
            continue
        if a.q and a.q.lower() not in c["name"].lower():
            continue
        row(c["id"], c["status"], cl.get(str(c.get("client_id")), "-"), rev.get(c["id"], ""), c["name"])


def vars_in(t):
    return sorted(set(re.findall(r"\{\{\s*([A-Za-z0-9_ -]+?)\s*\}\}", t or "")))


def campaign_accounts(c):
    return call("GET", f"campaigns/{c}/email-accounts") or []


def cmd_campaign(a):
    c = cid(a.campaign)
    d = call("GET", f"campaigns/{c}")
    if a.json:
        return emit_json(trim(d), a.fields)
    row("name", d["name"])
    row("id", d["id"], "client", clients().get(str(d.get("client_id")), "-"))
    row("status", d.get("status"))
    s = d.get("scheduler_cron_value") or {}
    days = "".join("SMTWTFS"[i] if i in (s.get("days") or []) else "." for i in range(7))
    row("schedule", f"{days} {s.get('startHour')}-{s.get('endHour')} {s.get('tz')}", f"start={d.get('schedule_start_time')}")
    row("limits", f"max_leads_per_day={d.get('max_leads_per_day')} min_gap={d.get('min_time_btwn_emails')}m "
                  f"followup%={d.get('follow_up_percentage')} plain_text={d.get('send_as_plain_text')} "
                  f"track={','.join(d.get('track_settings') or [])} stop={d.get('stop_lead_settings')}")
    acc = campaign_accounts(c)
    tags = {}
    for x in acc:
        for t in x.get("tags") or [{"tag_name": "untagged"}]:
            tags[t["tag_name"]] = tags.get(t["tag_name"], 0) + 1
    row("accounts", f"{len(acc)}", "tags: " + ", ".join(f"{k}={v}" for k, v in sorted(tags.items())),
        f"cap/day={sum(x.get('message_per_day') or 0 for x in acc)}")
    if a.accounts:
        for x in acc:
            row("  ", x["from_email"], x.get("from_name"), x.get("message_per_day"))
    for st in call("GET", f"campaigns/{c}/sequences") or []:
        variants = st.get("sequence_variants") or [{"subject": st.get("subject"), "email_body": st.get("email_body")}]
        for vi, v in enumerate(variants):
            subj = v.get("subject") or st.get("follow_up_subject") or ""
            body = v.get("email_body") or ""
            lab = f"step{st.get('seq_number')}" + (chr(97 + vi) if len(variants) > 1 else "")
            row(lab, f"delay={(st.get('seq_delay_details') or {}).get('delay_in_days')}d", f"subj={short(subj, 80)!r}",
                f"vars={','.join(vars_in(subj + body))}", f"body_chars={len(body)}")
            if a.bodies:
                print(html_to_text(body).strip() if a.full else short(html_to_text(body), 400))


def stats_row(d):
    ls = d.get("campaign_lead_stats") or {}
    return (short(d.get("name"), 45), d.get("status"), ls.get("total"), d.get("unique_sent_count"), d.get("sent_count"),
            d.get("reply_count"), d.get("bounce_count"), d.get("unsubscribed_count"), ls.get("interested"),
            ls.get("completed"), ls.get("inprogress"), ls.get("notStarted"), ls.get("blocked"))


def cmd_stats(a):
    row("campaign", "status", "leads", "contacted", "sent", "replies", "bounced", "unsub", "interested", "completed",
        "inprogress", "not_started", "blocked")
    if a.campaign:
        return row(*stats_row(call("GET", f"campaigns/{cid(a.campaign)}/analytics")))
    for c in all_campaigns():
        if not a.all and c["status"] in ("DRAFTED", "ARCHIVED"):
            continue
        row(*stats_row(call("GET", f"campaigns/{c['id']}/analytics")))


def cmd_daily(a):
    c = cid(a.campaign)
    end = a.end or time.strftime("%Y-%m-%d")
    start = a.start or time.strftime("%Y-%m-%d", time.localtime(time.time() - a.days * 86400))
    d = call("GET", f"campaigns/{c}/analytics-by-date", {"start_date": start, "end_date": end})
    print(json.dumps(trim(d, 80), separators=(",", ":")))


# ---------------------------------------------------------------- leads
def read_emails(args, file=None):
    em = []
    for x in args or []:
        em += [e.strip() for e in x.split(",") if e.strip()]
    if file:
        em += re.findall(r"[\w.+'-]+@[\w-]+(?:\.[\w-]+)+", open(file).read())
    seen, out = set(), []
    for e in em:
        if e.lower() not in seen:
            seen.add(e.lower())
            out.append(e)
    return out


def campaign_leads(c, limit=None):
    out, off = [], 0
    while True:
        n = 100 if limit is None else min(100, limit - len(out))
        d = call("GET", f"campaigns/{c}/leads", {"offset": off, "limit": n})
        items = d.get("data") or []
        out += items
        off += len(items)
        if not items or len(items) < n or (limit and len(out) >= limit) or off >= int(d.get("total_leads") or 0):
            return out


def lead_by_email(e):
    d = call("GET", "leads/", {"email": e})
    return d if isinstance(d, dict) and d.get("id") else None


def leads_in(c, emails):
    """{email_lower: {'lead':..., 'status':..., 'map_id':...}} for emails in campaign c."""
    want = {e.lower() for e in emails}
    if len(emails) > 60:  # cheaper to page the campaign than look up one by one
        out = {}
        for m in campaign_leads(c):
            em = (m.get("lead") or {}).get("email", "").lower()
            if em in want:
                out[em] = {"lead": m["lead"], "status": m.get("status"), "category": m.get("lead_category_id")}
        return out
    out = {}
    for e in emails:
        l = lead_by_email(e)
        if not l:
            continue
        camps = {int(x.get("campaign_id") or x.get("id") or 0): x for x in (l.get("lead_campaign_data") or [])}
        if camps and c not in camps:
            continue
        x = camps.get(c, {})
        out[e.lower()] = {"lead": l, "status": x.get("lead_status") or x.get("status"),
                          "category": x.get("lead_category_id")}
    return out


def cmd_leads(a):
    c = cid(a.campaign)
    emails = read_emails(a.email, a.file)
    if emails:
        rows = [{"lead": v["lead"], "status": v["status"], "lead_category_id": v["category"]}
                for v in leads_in(c, emails).values()]
    else:
        rows = campaign_leads(c, a.limit)
    if a.json:
        return emit_json(rows if a.full else [trim(x) for x in rows], a.fields)
    if a.fields:
        fs = a.fields.split(",")
        row(*fs)
        for m in rows:
            l = m["lead"]
            row(*[short(l.get(f) if f in l else (m.get(f) if f in m else (l.get("custom_fields") or {}).get(f)),
                        0 if a.full else TRUNC) for f in fs])
        return
    row("email", "status", "category", "company", "fields")
    for m in rows:
        l = m["lead"]
        row(l.get("email"), m.get("status"), m.get("lead_category_id") or "", short(l.get("company_name"), 30),
            ",".join(sorted((l.get("custom_fields") or {}).keys())))
    print(f"# {len(rows)} leads", file=sys.stderr)


def load_file_leads(path):
    d = json.load(open(path))
    if isinstance(d, dict):
        d = d.get("leads") or d.get("lead_list") or d.get("items") or list(d.values())
    return d


def fields_of(w):
    return w.get("custom_fields") or w.get("custom_variables") or {}


def norm(v):
    return "" if v is None else str(v)


def cmd_verify(a):
    c = cid(a.campaign)
    want = load_file_leads(a.file)
    got = leads_in(c, [w["email"] for w in want])
    bad = 0
    for w in want:
        g = got.get(w["email"].lower())
        if not g:
            bad += 1
            row("MISSING", w["email"])
            continue
        l = g["lead"]
        cf = l.get("custom_fields") or {}
        pairs = [(k, v, cf.get(k)) for k, v in fields_of(w).items()]
        pairs += [(k, w[k], l.get(k)) for k in CORE if w.get(k) not in (None, "")]
        for k, v, have in pairs:
            if norm(have) != norm(v):
                bad += 1
                hv, wv = norm(have), norm(v)
                i = next((i for i, (x, y) in enumerate(zip(hv, wv)) if x != y), min(len(hv), len(wv)))
                row("DIFF", w["email"], k, f"at char {i}", f"want={wv[max(0, i - 20):i + 40]!r}",
                    f"have={hv[max(0, i - 20):i + 40]!r}")
    present = sum(1 for w in want if w["email"].lower() in got)
    row("RESULT", "OK" if not bad else "PROBLEMS", f"{present}/{len(want)} present", f"{bad} issue(s)")


def blocklist(fresh=False):
    def pull():
        out, off = [], 0
        while True:
            d = call("GET", "leads/get-domain-block-list", {"offset": off, "limit": 1000})
            items = d if isinstance(d, list) else d.get("data") or []
            out += [(x.get("email_or_domain") or "").lower() for x in items]
            off += len(items)
            if len(items) < 1000:
                return sorted(set(out) - {""})
    return set(cached("blocklist", 3600, pull, fresh))


def cmd_blocked(a):
    bl = blocklist(a.fresh)
    items = [e for e in read_emails(a.items, a.file)]
    hit = 0
    for e in items:
        dom = e.split("@")[-1].lower()
        if e.lower() in bl or dom in bl:
            hit += 1
            row("BLOCKED", e, "email" if e.lower() in bl else "domain")
    row("RESULT", f"{hit} blocked of {len(items)}", f"blocklist size {len(bl)}")


def cmd_where(a):
    names = {c["id"]: c["name"] for c in all_campaigns()}
    bl = set() if a.no_blocklist else blocklist()
    for e in read_emails(a.emails, a.file):
        l = lead_by_email(e)
        camps = []
        if l:
            for x in l.get("lead_campaign_data") or []:
                i = int(x.get("campaign_id") or 0)
                stt = x.get("lead_status") or x.get("status")
                camps.append(short(names.get(i, i), 40) + (f"[{stt}]" if stt else "") + f" last={(x.get('last_sent_at') or '')[:10]}")
        dom = e.split("@")[-1].lower()
        blk = ("BLOCKED:" + ("email" if e.lower() in bl else "domain")) if (e.lower() in bl or dom in bl) else ""
        row(e, blk, "; ".join(camps) if camps else ("lead, no campaign" if l else "-"))


def campaign_status(c):
    return call("GET", f"campaigns/{c}").get("status")


def cmd_add(a):
    c = cid(a.campaign)
    leads = load_file_leads(a.file)
    st = campaign_status(c)
    print(f"# target: {cname(c)} [{st}], {len(leads)} leads", file=sys.stderr)
    if st == "ACTIVE":
        print("# WARNING: campaign is ACTIVE: new leads start sending in the next schedule window", file=sys.stderr)
    if not a.yes:
        die("dry run only. Re-run with --yes once the user has authorised this import.", 2)
    keep = CORE + ["email", "custom_fields", "company_url"]
    tot = {}
    for i in range(0, len(leads), 100):
        batch = []
        for l in leads[i:i + 100]:
            b = {k: v for k, v in l.items() if k in keep}
            if "custom_variables" in l and "custom_fields" not in b:
                b["custom_fields"] = l["custom_variables"]
            batch.append(b)
        r = call("POST", f"campaigns/{c}/leads", body={"lead_list": batch, "settings": {
            "ignore_global_block_list": False, "ignore_unsubscribe_list": False,
            "ignore_duplicate_leads_in_other_campaign": bool(a.recontact)}})
        for k, v in (r or {}).items():
            if isinstance(v, int) and not isinstance(v, bool):
                tot[k] = tot.get(k, 0) + v
    row("RESULT", *[f"{k}={v}" for k, v in tot.items()])
    st2 = campaign_status(c)
    if st2 != st:
        row("STATUS-CHANGED", f"{st} -> {st2}", "tell the user")


def cmd_set_fields(a):
    c = cid(a.campaign)
    want = load_file_leads(a.file)
    got = leads_in(c, [w["email"] for w in want])
    if not a.yes:
        die(f"dry run: would update {len(got)} of {len(want)} leads. Add --yes.", 2)
    n = 0
    for w in want:
        g = got.get(w["email"].lower())
        if not g:
            row("MISSING", w["email"])
            continue
        l = g["lead"]
        body = {"email": l["email"], "custom_fields": {**(l.get("custom_fields") or {}), **fields_of(w)}}
        body.update({k: w[k] for k in CORE if w.get(k) not in (None, "")})
        call("POST", f"campaigns/{c}/leads/{l['id']}", body=body)
        n += 1
    row("RESULT", f"updated {n}/{len(want)}", "run `sl verify` to confirm")


def cmd_rm(a):
    c = cid(a.campaign)
    emails = read_emails(a.emails, a.file)
    got = leads_in(c, emails)
    for e, g in got.items():
        row("DELETED" if a.yes else "WILL-DELETE", e)
        if a.yes:
            call("DELETE", f"campaigns/{c}/leads/{g['lead']['id']}")
    for e in sorted({x.lower() for x in emails} - set(got)):
        row("NOT-IN-CAMPAIGN", e)
    if not a.yes:
        die("dry run. Add --yes once the user approved deleting these leads.", 2)


def cmd_pause(a):
    c = cid(a.campaign)
    if not a.yes:
        die("add --yes to pause", 2)
    call("POST", f"campaigns/{c}/status", body={"status": "PAUSED"})
    row("status", campaign_status(c))


# ---------------------------------------------------------------- inbox
def categories():
    return {int(x["id"]): x["name"] for x in cached("categories", 86400, lambda: call("GET", "leads/fetch-categories"))}


def history(c, lead_id):
    d = call("GET", f"campaigns/{c}/leads/{lead_id}/message-history")
    return d.get("history", []) if isinstance(d, dict) else d


def msg_text(m):
    return strip_quoted(html_to_text(m.get("email_body") or "")).strip()


def cmd_replies(a):
    cat = categories()
    want_c = cid(a.campaign) if a.campaign else None
    out, off = [], 0
    while len(out) < a.limit and off < 2000:
        body = {"offset": off, "limit": 20}
        if want_c:
            body["filters"] = {"campaignId": want_c}
        d = call("POST", "master-inbox/inbox-replies", body=body)
        items = d.get("data") or []
        for x in items:
            if want_c and x.get("email_campaign_id") != want_c:
                continue
            if a.unread and not x.get("has_new_unread_email"):
                continue
            cn = cat.get(x.get("lead_category_id"), "")
            if not a.auto and cn.lower() in ("out of office", "sender originated bounce"):
                continue
            if a.category and a.category.lower() not in cn.lower():
                continue
            if a.since and (x.get("last_reply_time") or "") < a.since:
                continue
            out.append(x)
        off += len(items)
        if len(items) < 20:
            break
    for x in out[: a.limit]:
        txt = ""
        if not a.no_body:
            h = history(x["email_campaign_id"], x["email_lead_id"])
            le = (x.get("lead_email") or "").lower()
            last = [m for m in h if m.get("type") == "REPLY" and le in (m.get("from") or "").lower()] or \
                   [m for m in h if m.get("type") == "REPLY"]
            txt = short(msg_text(last[-1]), a.chars) if last else ""
        row(day(x.get("last_reply_time")), x.get("lead_email"), short(x.get("email_campaign_name"), 30),
            cat.get(x.get("lead_category_id"), "-"), "UNREAD" if x.get("has_new_unread_email") else "", txt)


def cmd_thread(a):
    l = lead_by_email(a.email) or die("lead not found")
    camps = [int(x.get("campaign_id")) for x in l.get("lead_campaign_data") or [] if x.get("campaign_id")]
    cs = [cid(a.campaign)] if a.campaign else camps
    if not cs:
        die("lead is in no campaign; pass one")
    for c in cs:
        print(f"=== {cname(c)} ({c}) lead_id={l['id']}")
        for m in history(c, l["id"]):
            t = msg_text(m)
            print(f"--- {day(m.get('time'))} {m.get('type')} {m.get('from')} → {m.get('to')} | "
                  f"stats_id={m.get('stats_id')} message_id={m.get('message_id')}")
            print(t if a.full else short(t, a.chars))


def cmd_accounts(a):
    def pull():
        out, off = [], 0
        while True:
            d = call("GET", "email-accounts/", {"offset": off, "limit": 100})
            out += [{"id": x["id"], "email": x["from_email"], "name": x.get("from_name"),
                     "tags": [t["tag_name"] for t in x.get("tags") or []], "per_day": x.get("message_per_day"),
                     "sent_today": x.get("daily_sent_count"), "smtp": x.get("is_smtp_success"),
                     "imap": x.get("is_imap_success"), "warmup": (x.get("warmup_details") or {}).get("status"),
                     "rep": (x.get("warmup_details") or {}).get("warmup_reputation"),
                     "campaigns": x.get("campaign_count"), "client_id": x.get("client_id")} for x in d]
            off += len(d)
            if len(d) < 100:
                return out
    accts = cached("accounts", 600, pull, a.fresh)
    accts = [x for x in accts if (not a.tag or a.tag.lower() in [t.lower() for t in x["tags"]])
             and (not a.q or a.q.lower() in x["email"].lower())]
    if a.summary:
        by = {}
        for x in accts:
            for t in x["tags"] or ["untagged"]:
                b = by.setdefault(t, [0, 0, 0, 0])
                b[0] += 1
                b[1] += bool(x["smtp"] and x["imap"])
                b[2] += x["per_day"] or 0
                b[3] += x["sent_today"] or 0
        row("tag", "accounts", "connected", "cap_per_day", "sent_today")
        for t, b in sorted(by.items()):
            row(t, *b)
        return
    row("email", "name", "tags", "per_day", "sent_today", "ok", "warmup", "rep", "campaigns")
    for x in accts:
        row(x["email"], x["name"], ",".join(x["tags"]), x["per_day"], x["sent_today"],
            "ok" if x["smtp"] and x["imap"] else "ERR", x["warmup"], x["rep"], x["campaigns"])


def cmd_clients(a):
    for k, v in clients().items():
        row(k, v)


# ---------------------------------------------------------------- raw
def kv(pairs):
    return dict(p.partition("=")[::2] for p in pairs or [])


def cmd_get(a):
    d = call("GET", a.path, kv(a.params))
    items = d.get("data") if isinstance(d, dict) and isinstance(d.get("data"), list) else d
    emit_json(items if a.full else trim(items, a.chars), a.fields)


def cmd_send(a):
    if not a.yes:
        die("raw write: add --yes once the user authorised it", 2)
    body = json.load(open(a.body[1:])) if a.body.startswith("@") else json.loads(a.body)
    if re.search(r"/status/?$", a.path) and str(body.get("status", "")).upper() in ("START", "ACTIVE", "RESUME"):
        die("starting a campaign is the user's send button: they do it in Smartlead")
    if re.search(r"/resume/?$", a.path):
        die("resuming is the user's call: they do it in Smartlead")
    emit_json(trim(call(a.method.upper(), a.path, body=body), a.chars), a.fields)


def cmd_alias(a):
    al = load_aliases()
    if a.name and a.campaign:
        al[a.name] = cid(a.campaign)
        os.makedirs(CONF, exist_ok=True)
        json.dump(al, open(ALIASES, "w"), indent=1)
    for k, v in al.items():
        row(k, v, cname(int(v)))


def cmd_key(a):
    """Save the API key to ~/.config/sl/key (mode 600) without echoing it."""
    import getpass
    k = getpass.getpass("Smartlead API key (Settings > API key; input hidden): ").strip()
    if not k:
        die("nothing entered")
    os.makedirs(CONF, mode=0o700, exist_ok=True)
    p = os.path.join(CONF, "key")
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(k)
    os.chmod(p, 0o600)
    print("saved " + p)


# ---------------------------------------------------------------- cli
def main():
    P = argparse.ArgumentParser(prog="sl", description="Token-lean Smartlead CLI")
    P.add_argument("--version", action="version", version="sl " + VERSION)
    S = P.add_subparsers(dest="cmd", required=True)

    def sp(name, fn, h):
        p = S.add_parser(name, help=h)
        p.set_defaults(fn=fn)
        return p

    p = sp("campaigns", cmd_campaigns, "id status client alias name")
    p.add_argument("-s", "--status", help="ACTIVE|PAUSED|DRAFTED|COMPLETED|STOPPED")
    p.add_argument("-q")
    p = sp("campaign", cmd_campaign, "settings, schedule, account tags, steps+vars")
    p.add_argument("campaign")
    p.add_argument("--bodies", action="store_true")
    p.add_argument("--accounts", action="store_true", help="list each sending account")
    p.add_argument("--full", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--fields")
    p = sp("stats", cmd_stats, "analytics (one campaign, or all non-draft)")
    p.add_argument("campaign", nargs="?")
    p.add_argument("--all", action="store_true")
    p = sp("daily", cmd_daily, "analytics by date")
    p.add_argument("campaign")
    p.add_argument("--start")
    p.add_argument("--end")
    p.add_argument("--days", type=int, default=14)
    p = sp("leads", cmd_leads, "leads in a campaign")
    p.add_argument("campaign")
    p.add_argument("-e", "--email", action="append")
    p.add_argument("-f", "--file")
    p.add_argument("--fields", help="e.g. email,first_name,Subject,Email_1")
    p.add_argument("--limit", type=int)
    p.add_argument("--full", action="store_true")
    p.add_argument("--json", action="store_true")
    p = sp("verify", cmd_verify, "check a lead file against live leads; prints only problems")
    p.add_argument("campaign")
    p.add_argument("file")
    p = sp("where", cmd_where, "campaigns + blocklist status per email")
    p.add_argument("emails", nargs="*")
    p.add_argument("-f", "--file")
    p.add_argument("--no-blocklist", action="store_true")
    p = sp("blocked", cmd_blocked, "bulk global block-list check (cached 1h)")
    p.add_argument("items", nargs="*")
    p.add_argument("-f", "--file")
    p.add_argument("--fresh", action="store_true")
    p = sp("add", cmd_add, "add leads from JSON (dry run unless --yes)")
    p.add_argument("campaign")
    p.add_argument("file")
    p.add_argument("--recontact", action="store_true", help="allow leads already in other campaigns")
    p.add_argument("--yes", action="store_true")
    p = sp("set-fields", cmd_set_fields, "merge custom_fields into existing leads")
    p.add_argument("campaign")
    p.add_argument("file")
    p.add_argument("--yes", action="store_true")
    p = sp("rm", cmd_rm, "delete leads from a campaign")
    p.add_argument("campaign")
    p.add_argument("emails", nargs="*")
    p.add_argument("-f", "--file")
    p.add_argument("--yes", action="store_true")
    p = sp("pause", cmd_pause, "pause a campaign")
    p.add_argument("campaign")
    p.add_argument("--yes", action="store_true")
    p = sp("replies", cmd_replies, "master inbox, newest first, with last reply text")
    p.add_argument("campaign", nargs="?")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--since")
    p.add_argument("--unread", action="store_true")
    p.add_argument("--category", help="e.g. interested, 'not interested', 'meeting'")
    p.add_argument("--auto", action="store_true", help="keep out-of-office and bounces")
    p.add_argument("--no-body", action="store_true", help="skip fetching reply text (1 call per row)")
    p.add_argument("--chars", type=int, default=200)
    p = sp("thread", cmd_thread, "whole conversation with one lead")
    p.add_argument("email")
    p.add_argument("campaign", nargs="?")
    p.add_argument("--full", action="store_true")
    p.add_argument("--chars", type=int, default=600)
    p = sp("accounts", cmd_accounts, "sending accounts (cached 10 min)")
    p.add_argument("-q")
    p.add_argument("--tag")
    p.add_argument("--summary", action="store_true")
    p.add_argument("--fresh", action="store_true")
    sp("clients", cmd_clients, "client ids and names")
    p = sp("get", cmd_get, "raw GET, trimmed: sl get path k=v --fields a,b")
    p.add_argument("path")
    p.add_argument("params", nargs="*")
    p.add_argument("--fields")
    p.add_argument("--full", action="store_true")
    p.add_argument("--chars", type=int, default=TRUNC)
    p = sp("send", cmd_send, "raw write: sl send POST path '{json}'|@file --yes")
    p.add_argument("method", choices=["POST", "PATCH", "DELETE", "post", "patch", "delete"])
    p.add_argument("path")
    p.add_argument("body", nargs="?", default="{}")
    p.add_argument("--fields")
    p.add_argument("--chars", type=int, default=TRUNC)
    p.add_argument("--yes", action="store_true")
    sp("key", cmd_key, "save your API key to ~/.config/sl/key (hidden input)")
    p = sp("alias", cmd_alias, "list aliases or set one: sl alias MAIN <id|name>")
    p.add_argument("name", nargs="?")
    p.add_argument("campaign", nargs="?")
    a = P.parse_args()
    if a.cmd != "key":
        api_key()  # fail early with setup help, before any output
    try:
        a.fn(a)
    except BrokenPipeError:
        pass
    except json.JSONDecodeError as e:
        die(f"could not read JSON ({e.msg}, line {e.lineno}): lead files must be a JSON list of leads")


if __name__ == "__main__":
    main()
