"""The review. First the vault's coverage: privileged accounts outside it, with no owner, enabled and unused, and the
break-glass accounts. Then the rotations: failing, switched off or overdue. Then the use: logons with no checkout behind
them, checkouts with no ticket, tier 0 sessions not recorded. Then who can open the safes: leavers, safes nobody has
reviewed, tier 0 safes open to too many people. Then the workstations: users who are local administrators and devices
with no LAPS. Each finding has a severity, an owner and a due date; a score; decisions."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from .model import Account, Data, _norm

AREAS = {"coverage": "Vault coverage", "rotation": "Rotation", "use": "Use and checkouts", "safes": "Who can open the safes",
         "endpoints": "Workstation admin rights"}
SEV = {"RED": 0, "AMBER": 1}
HUMAN_USE = {"domain admin", "enterprise admin", "global admin", "break-glass", "local admin", "root", "network admin", "database admin",
             "cloud admin", "application admin", "vendor", "personal admin"}
# accounts held by people, which should not sit unused: a server's local Administrator kept for break-fix may
DORMANT_TYPES = {"domain admin", "enterprise admin", "global admin", "cloud admin", "application admin", "vendor", "personal admin"}


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    owner: str = ""
    due: datetime | None = None
    action: str = ""
    brief: str = ""


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    accounts: list[dict] = field(default_factory=list)
    safes: list[dict] = field(default_factory=list)
    checkouts: list[dict] = field(default_factory=list)
    onboarding: list[dict] = field(default_factory=list)
    sites: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"
    clean: int = 0
    total: int = 0


def pl(n: float, word: str, plural: str | None = None) -> str:
    return f"{n:g} {word if n == 1 else plural or word + 's'}"


def _list(xs, n: int = 6) -> str:
    xs = list(xs)
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def workday(x: datetime) -> datetime:
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x


def review(d: Data) -> Review:
    s, own = d.settings, d.settings.owners
    rv = Review()
    now = s.review
    today = now.date()
    bad = defaultdict(set)
    accounts = [a for a in d.accounts]
    by_key = {}
    for a in accounts:
        by_key.setdefault(_norm(a.key), a)
        by_key.setdefault(_norm(a.name), a)

    def add(f: Finding, keys=(), days: int | None = None):
        f.due = workday(datetime.combine(today + timedelta(days=days if days is not None else 1 if f.severity == "RED" else 10), time(17, 0)))
        rv.findings.append(f)
        for k in keys:
            bad[k].add(f.code)

    def group(code, sev, area, subject, xs, what, owner, act, brief, days=None, item=None):
        if xs:
            add(Finding(code, sev, area, subject, f"{subject}: {pl(len(xs), 'account')} {what}: " + _list(item(a) if item else a.key for a in xs),
                        owner, None, act, brief), [a.key for a in xs], days)

    # --- vault coverage
    out = [a for a in accounts if not a.vaulted and a.enabled]
    for k in sorted({a.type for a in out}, key=lambda k: (min(a.tier for a in out if a.type == k), k)):
        xs = [a for a in out if a.type == k]
        red = any(a.tier == 0 for a in xs)
        old = [a for a in xs if a.rotated and (today - a.rotated).days > s.password_days]
        group("NOT-VAULTED", "RED" if red else "AMBER", "coverage", k, xs, "outside the vault"
              + (f", {len(old)} with a password older than {pl(s.password_days, 'day')}" if old else ""), own["pam"],
              "Onboard them to a safe with automatic rotation (onboarding.csv has the safe and the platform to use), and rotate the password on the way in",
              f"{k}: {pl(len(xs), 'account')} outside the vault", 2 if red else 20,
              lambda a: f"{a.key}" + (f" (tier {a.tier})" if a.tier == 0 else "") + (f", last set {a.rotated:%b %Y}" if a.rotated else ""))
    noowner = [a for a in accounts if a.enabled and not a.owner]
    group("NO-OWNER", "AMBER", "coverage", "Accounts", noowner, "with no owner to answer for them", own["identity"],
          "Name an owner for each one (the team of the system it belongs to); an account nobody claims is disabled",
          f"{pl(len(noowner), 'account')} with no owner", 20)
    dormant = [a for a in accounts if a.enabled and a.type in DORMANT_TYPES
               and (a.logon is None or (now - a.logon).days > s.dormant_days)]
    group("DORMANT", "AMBER", "coverage", "Accounts", dormant, f"enabled and not used in {s.dormant_days} days", own["identity"],
          "Disable them after asking the owner; delete them a month later if nobody misses them", f"{pl(len(dormant), 'dormant account')}", 20,
          lambda a: f"{a.key} ({'never' if not a.logon else 'last ' + format(a.logon, '%d %b %Y')})")
    for a in [a for a in accounts if a.type == "break-glass" and a.enabled]:
        if not a.tested or (today - a.tested).days > s.breakglass_test_days:
            add(Finding("BREAKGLASS-TEST", "AMBER", "coverage", a.key, f"{a.key}: break-glass account " + (f"last tested on {a.tested:%d %b %Y}" if a.tested
                        else "never tested") + f"; it should be tested every {pl(s.breakglass_test_days, 'day')}", own["identity"], None,
                        "Test the sign-in under the emergency procedure, record it, and rotate the password afterwards", f"{a.name}: not tested"),
                [a.key], 10)

    # --- rotation
    failing = [a for a in accounts if a.vaulted and a.status == "failed"]
    for sys_ in sorted({a.safe or "?" for a in failing}):
        xs = [a for a in failing if (a.safe or "?") == sys_]
        since = min((a.failed_since for a in xs if a.failed_since), default=None)
        long_ = bool(since and (today - since).days > s.failed_days)
        red = long_ or any(a.tier == 0 for a in xs)
        group("ROTATION-FAILED", "RED" if red else "AMBER", "rotation", sys_, xs, "whose rotation is failing"
              + (f" since {since:%a %d %b}" if since else ""), own["pam"],
              "Find the common cause (network path from the vault to the systems, a changed password, a locked account) and reconcile them",
              f"{sys_}: {pl(len(xs), 'rotation')} failing", 1 if red else 5, lambda a: a.key + (f" (tier {a.tier})" if a.tier == 0 else ""))
    def overdue(a: Account) -> bool:
        return bool(a.rotated and (today - a.rotated).days > (a.days or s.rotation_days) * 2)
    # a break-glass account is often rotated by hand after each test: only overdue counts for it
    off = [a for a in accounts if a.vaulted and a.status != "failed" and (overdue(a) or (not a.auto and a.type != "break-glass"))]
    if off:
        red = any(a.tier == 0 for a in off)
        add(Finding("ROTATION-OFF", "RED" if red else "AMBER", "rotation", "Vault", f"{pl(len(off), 'account')} in the vault that are not rotated "
                    "(automatic rotation switched off, or overdue twice their period): " + _list(
                        f"{a.key}{' (tier 0)' if a.tier == 0 else ''}, " + (f"last {a.rotated:%b %Y}" if a.rotated else "never") for a in off),
                    own["pam"], None, "Switch rotation back on; where an application breaks when the password changes, move it to a managed identity or a "
                    "gMSA, or fetch the password from the vault at run time", f"{pl(len(off), 'account')} not rotated"), [a.key for a in off],
            2 if red else 15)

    # --- use
    since = now - timedelta(days=s.checkout_days)
    recent = [c for c in d.checkouts if c.time and c.time >= since]
    co_by = defaultdict(list)
    for c in d.checkouts:
        a = by_key.get(_norm(c.account))
        if a:
            co_by[a.key].append(c)
    direct = []
    for a in accounts:
        if not (a.vaulted and a.type in HUMAN_USE and a.logon and a.logon >= since):
            continue
        covered = any(c.time and c.time - timedelta(minutes=15) <= a.logon <= c.time + timedelta(minutes=max(c.minutes or 0, 480))
                      for c in co_by[a.key])
        if not covered:
            direct.append(a)
    for a in direct:
        last = max((c.time for c in co_by[a.key] if c.time), default=None)
        add(Finding("DIRECT-LOGON", "RED", "use", a.key, f"{a.key}: signed in on {a.logon:%a %d %b at %H:%M} with no checkout from the vault "
                    + (f"(the last one was on {last:%d %b})" if last else "(no checkout at all)") + ", so someone knows the password",
                    own["pam"], None, "Rotate the password now, find who signed in (the system's logs and the SIEM) and how they had it",
                    f"{a.name}: signed in with no checkout"), [a.key], 0)
    noticket = [c for c in recent if not c.ticket.strip()]
    if noticket:
        users = Counter(c.user or "?" for c in noticket)
        add(Finding("CHECKOUT-NO-TICKET", "AMBER", "use", "Checkouts", f"{pl(len(noticket), 'checkout')} in the last {s.checkout_days} days with no "
                    "ticket or reason: " + _list(f"{u} ({n})" for u, n in users.most_common()), own["pam"], None,
                    "Make the reason and the ticket mandatory on the tier 0 and tier 1 platforms, and ask each user about theirs",
                    f"{pl(len(noticket), 'checkout')} with no ticket"), [by_key[_norm(c.account)].key for c in noticket if _norm(c.account) in by_key])
    unrec = [c for c in recent if c.recorded is False and _norm(c.account) in by_key and by_key[_norm(c.account)].tier == 0]
    if unrec:
        add(Finding("NOT-RECORDED", "AMBER", "use", "Checkouts", f"{pl(len(unrec), 'tier 0 session')} in the last {s.checkout_days} days not recorded: "
                    + _list(f"{c.account} by {c.user or '?'} on {c.time:%d %b}" for c in unrec), own["pam"], None,
                    "Connect to tier 0 only through the session manager (with recording), and block direct RDP and SSH with these accounts",
                    f"{pl(len(unrec), 'tier 0 session')} not recorded"), [by_key[_norm(c.account)].key for c in unrec])

    # --- who can open the safes
    tiers = {_norm(x.name): x for x in d.safes}
    leavers = [m for m in d.members if m.status != "active"]
    for sf in sorted({m.safe for m in leavers}):
        ms = [m for m in leavers if m.safe == sf]
        t0 = tiers.get(_norm(sf))
        add(Finding("SAFE-LEAVER", "RED", "safes", sf, f"{sf}: still open to {pl(len(ms), 'member')} who left or {'was' if len(ms) == 1 else 'were'} "
                    "disabled, " + ("with rights to retrieve its passwords" if any(m.retrieve for m in ms) else "able to see it") + ": "
                    + _list(f"{m.member} ({m.status})" for m in ms)
                    + (" (tier 0 safe)" if t0 and t0.tier == 0 else ""), own["safe"], None,
                    "Remove them today, and rotate the passwords they could retrieve", f"{sf}: {pl(len(ms), 'leaver')}"), (), 0)
    for sf in d.safes:
        if not sf.reviewed or (today - sf.reviewed).days > s.review_days:
            add(Finding("SAFE-NO-REVIEW", "AMBER", "safes", sf.name, f"{sf.name}: members last reviewed "
                        + (f"on {sf.reviewed:%d %b %Y}" if sf.reviewed else "never") + f" (every {pl(s.review_days, 'day')})", sf.owner or own["safe"], None,
                        "Send the owner the member list to confirm or remove", f"{sf.name}: no review"), (), 15)
        ret = [m for m in d.members if _norm(m.safe) == _norm(sf.name) and m.retrieve and m.status == "active"]
        if sf.tier == 0 and len(ret) > s.max_retrievers:
            add(Finding("SAFE-WIDE", "AMBER", "safes", sf.name, f"{sf.name}: {len(ret)} members can retrieve tier 0 passwords (limit {s.max_retrievers}): "
                        + _list(m.member for m in ret), sf.owner or own["safe"], None,
                        "Keep retrieve for the few who need it; give the rest 'use' through the session manager, or dual control",
                        f"{sf.name}: {len(ret)} can retrieve"), (), 15)

    # --- workstation admin rights
    allowed = {_norm(x) for x in s.allowed_local_admins}
    for site in sorted({e.site for e in d.endpoints}):
        es = [e for e in d.endpoints if e.site == site]
        extra = [e for e in es if [x for x in e.admins if _norm(x) not in allowed]]
        if extra:
            with_epm = sum(1 for e in extra if e.epm)
            add(Finding("LOCAL-ADMIN", "AMBER", "endpoints", site or "?", f"{site or '?'}: {pl(len(extra), 'workstation')} of {len(es)} where users are "
                        "local administrators" + (f" ({with_epm} of them already have elevation rules that make it unnecessary)" if with_epm else "")
                        + ": " + _list([f"{e.name} ({', '.join(x for x in e.admins if _norm(x) not in allowed)})" for e in extra], 4), own["workplace"], None,
                        "Take the right away (Intune account protection policy) and cover what they need with elevation rules",
                        f"{site}: {pl(len(extra), 'local admin')}"), (), 20)
        nolaps = [e for e in es if not e.laps or (e.laps_set and (today - e.laps_set).days > s.laps_days)]
        if nolaps:
            add(Finding("NO-LAPS", "AMBER", "endpoints", site or "?", f"{site or '?'}: {pl(len(nolaps), 'workstation')} with no LAPS or a LAPS password "
                        f"older than {pl(s.laps_days, 'day')}: " + _list(e.name for e in nolaps), own["workplace"], None,
                        "Apply the Windows LAPS policy to them, and check why the old ones stopped rotating (offline, policy, permissions)",
                        f"{site}: {pl(len(nolaps), 'device')} with no LAPS"), (), 20)

    # --- tables
    for a in accounts:
        cos = co_by[a.key]
        last = max((c.time for c in cos if c.time), default=None)
        rv.accounts.append({"account": a.name, "system": a.system, "type": a.type, "tier": a.tier, "owner": a.owner, "in_vault": "yes" if a.vaulted else "no",
                            "safe": a.safe, "auto_rotate": "yes" if a.auto else "no", "last_rotated": f"{a.rotated:%Y-%m-%d}" if a.rotated else "",
                            "rotation": a.status, "last_logon": f"{a.logon:%Y-%m-%d %H:%M}" if a.logon else "",
                            "last_checkout": f"{last:%Y-%m-%d %H:%M}" if last else "", "enabled": "yes" if a.enabled else "no",
                            "findings": " ".join(sorted(bad[a.key]))})
        if not a.vaulted and a.enabled:
            rv.onboarding.append({"account": a.name, "system": a.system, "type": a.type, "tier": a.tier, "owner": a.owner,
                                  "suggested_safe": f"T{a.tier}-{a.type.title().replace(' ', '')}", "rotate_every_days": 7 if a.tier == 0 else s.rotation_days,
                                  "password_last_set": f"{a.rotated:%Y-%m-%d}" if a.rotated else "", "priority": "now" if a.tier == 0 else "next change"})
    rv.onboarding.sort(key=lambda r: (r["tier"], r["type"], r["account"]))
    for sf in d.safes:
        ms = [m for m in d.members if _norm(m.safe) == _norm(sf.name)]
        rv.safes.append({"safe": sf.name, "tier": sf.tier, "owner": sf.owner, "last_review": f"{sf.reviewed:%Y-%m-%d}" if sf.reviewed else "",
                         "accounts": sum(1 for a in accounts if _norm(a.safe) == _norm(sf.name)), "members": len(ms),
                         "can_retrieve": sum(1 for m in ms if m.retrieve and m.status == "active"), "leavers": sum(1 for m in ms if m.status != "active"),
                         "findings": " ".join(sorted({f.code for f in rv.findings if f.subject == sf.name}))})
    for c in sorted(recent, key=lambda c: c.time):
        a = by_key.get(_norm(c.account))
        flags = [x for x, v in (("no ticket", not c.ticket.strip()), ("not recorded", c.recorded is False and a and a.tier == 0)) if v]
        rv.checkouts.append({"time": f"{c.time:%Y-%m-%d %H:%M}", "account": c.account, "tier": a.tier if a else "", "user": c.user, "ticket": c.ticket,
                             "recorded": "" if c.recorded is None else "yes" if c.recorded else "no", "minutes": "" if c.minutes is None else f"{c.minutes:g}",
                             "flags": "; ".join(flags)})
    for site in sorted({e.site for e in d.endpoints}):
        es = [e for e in d.endpoints if e.site == site]
        rv.sites.append({"site": site, "workstations": len(es), "users_local_admin": sum(1 for e in es if [x for x in e.admins if _norm(x) not in allowed]),
                         "with_epm": sum(1 for e in es if e.epm), "no_laps": sum(1 for e in es if not e.laps or (e.laps_set and (today - e.laps_set).days >
                                                                                                                    s.laps_days))})

    rv.total = len(accounts)
    rv.clean = sum(1 for a in accounts if not bad[a.key])
    rv.score = pct(rv.clean, rv.total) if rv.total else 100.0

    def has(*codes, sev=None):
        return [f for f in rv.findings if f.code in codes and (sev is None or f.severity == sev)]

    def dec(t, fs, owner_, days_):
        if fs:
            rv.decisions.append({"decision": t, "detail": "; ".join(f.brief for f in fs), "owner": owner_,
                                 "due": workday(datetime.combine(today + timedelta(days=days_), time(17, 0)))})
    dec("Close the access nobody should have, today", has("DIRECT-LOGON", "SAFE-LEAVER") + has("NOT-VAULTED", sev="RED"), own["pam"], 1)
    dec("Fix the rotations", has("ROTATION-FAILED", "ROTATION-OFF"), own["pam"], 5)
    dec("Bring the rest into the vault, with an owner", has("NOT-VAULTED", sev="AMBER") + has("NO-OWNER", "DORMANT", "BREAKGLASS-TEST"), own["identity"], 20)
    dec("Make every checkout traceable", has("CHECKOUT-NO-TICKET", "NOT-RECORDED"), own["pam"], 15)
    dec("Have each owner review who can open their safe", has("SAFE-NO-REVIEW", "SAFE-WIDE"), own["safe"], 15)
    dec("Take local admin rights off the users", has("LOCAL-ADMIN", "NO-LAPS"), own["workplace"], 30)

    red = any(f.severity == "RED" for f in rv.findings)
    amber = any(f.severity == "AMBER" for f in rv.findings)
    rv.status = "RED" if red or rv.score < s.score_red else "AMBER" if amber or rv.score < s.score_amber else "GREEN"
    rv.findings.sort(key=lambda f: (SEV[f.severity], list(AREAS).index(f.area)))
    return rv


def summary(d: Data, rv: Review) -> dict:
    codes = [set(r["findings"].split()) for r in rv.accounts]
    return {"status": rv.status, "score": rv.score, "previous": d.settings.previous_score, "items": rv.total, "clean": rv.clean,
            "accounts": len(d.accounts), "vaulted": sum(1 for a in d.accounts if a.vaulted), "tier0": sum(1 for a in d.accounts if a.tier == 0),
            "outside": sum(1 for c in codes if "NOT-VAULTED" in c),
            "failing": sum(1 for c in codes if "ROTATION-FAILED" in c), "direct": sum(1 for c in codes if "DIRECT-LOGON" in c),
            "leavers": sum(1 for m in d.members if m.status != "active"),
            "local_admin": sum(r["users_local_admin"] for r in rv.sites), "workstations": len(d.endpoints),
            "red": sum(1 for f in rv.findings if f.severity == "RED"), "amber": sum(1 for f in rv.findings if f.severity == "AMBER"),
            "decisions": len(rv.decisions)}
