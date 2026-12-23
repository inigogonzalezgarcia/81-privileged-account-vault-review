"""Loading: every privileged account with its system, type, tier, owner, whether it is in the vault, its rotation and its
last logon (accounts.csv); the checkouts of the last weeks with who, why and whether the session was recorded
(checkouts.csv); the safes with their tier, owner and last access review (safes.csv) and who can open them (members.csv);
and the local administrators and LAPS of every workstation (endpoints.csv). Forgiving column names. accounts.csv is
required."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

ACCOUNT_ALIASES = {"name": ["Account", "UserName", "User name", "Username", "Name"], "system": ["System", "Address", "Target", "Host", "Server"],
                   "type": ["Type", "AccountType", "Category", "Platform type"], "platform": ["Platform", "PlatformID", "platformId"],
                   "tier": ["Tier", "Level"], "owner": ["Owner", "AccountOwner", "Responsible"], "vaulted": ["InVault", "Vaulted", "Onboarded", "Managed"],
                   "safe": ["Safe", "SafeName", "safeName", "Folder"], "auto": ["AutoRotate", "AutomaticManagement", "Auto rotate", "CPM"],
                   "days": ["RotationDays", "Rotation days", "ChangeEveryDays", "Policy days"], "rotated": ["LastRotated", "Last rotated", "LastChanged",
                                                                                                             "lastModifiedTime", "PasswordLastSet", "pwdLastSet"],
                   "status": ["RotationStatus", "LastRotationResult", "Status", "CPMStatus"], "failed_since": ["FailedSince", "Failing since", "FirstFailure"],
                   "logon": ["LastLogon", "Last logon", "LastUsed", "lastLogonTimestamp"], "enabled": ["Enabled", "Active", "State"],
                   "tested": ["LastTested", "Last tested", "LastTest"], "purpose": ["Purpose", "Description", "Use"]}
CHECKOUT_ALIASES = {"time": ["Time", "Date", "When", "CheckedOut"], "account": ["Account", "UserName", "Target account"],
                    "user": ["User", "RequestedBy", "By"], "ticket": ["Ticket", "Reason", "TicketID", "Change"],
                    "recorded": ["Recorded", "SessionRecorded", "Recording"], "minutes": ["Minutes", "Duration", "DurationMinutes"]}
SAFE_ALIASES = {"name": ["Safe", "SafeName", "Name"], "tier": ["Tier", "Level"], "owner": ["Owner", "SafeOwner"],
                "reviewed": ["LastReview", "LastReviewed", "Last review", "Reviewed"]}
MEMBER_ALIASES = {"safe": ["Safe", "SafeName"], "member": ["Member", "MemberName", "User", "Group"],
                  "retrieve": ["Retrieve", "RetrieveAccounts", "CanRetrieve", "Use"], "status": ["Status", "MemberStatus", "State"]}
ENDPOINT_ALIASES = {"name": ["Device", "DeviceName", "Computer", "Hostname"], "site": ["Site", "Location", "Office"], "user": ["User", "PrimaryUser"],
                    "admins": ["LocalAdmins", "Local admins", "Administrators", "LocalAdministrators"], "laps": ["LAPS", "LapsEnabled", "LAPS enabled"],
                    "laps_set": ["LAPSRotated", "LapsPasswordSet", "LAPS last set", "PasswordLastSet"], "epm": ["EPM", "PrivilegeManagement", "Elevation"]}
FILES = {"accounts.csv": "Privileged accounts", "checkouts.csv": "Checkouts", "safes.csv": "Safes", "members.csv": "Safe members",
         "endpoints.csv": "Workstations"}
TIER0_TYPES = {"domain admin", "enterprise admin", "global admin", "break-glass", "tier 0 service"}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def yes(v) -> bool:
    return _norm(v) in {"yes", "y", "true", "1", "x", "on", "si", "enabled", "active", "managed", "vaulted", "onboarded"}


def parse_dt(v) -> datetime | None:
    s = str(v or "").strip().replace("Z", "")
    if re.fullmatch(r"\d{9,10}", s):
        return datetime.fromtimestamp(int(s)) if int(s) > 0 else None
    if "." in s and ("T" in s or ":" in s):
        s = s.split(".")[0]
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s) if "T" in s else s
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d",
                "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def parse_d(v) -> date | None:
    x = parse_dt(v)
    return x.date() if x else None


def num(v) -> float | None:
    s = str(v or "").strip()
    try:
        return float(s.replace(",", ".")) if s else None
    except ValueError:
        return None


def items(v) -> list[str]:
    return [x.strip() for x in re.split(r"[;|,\n]", str(v or "")) if x.strip()]


def kind(v) -> str:
    """The type of account, normalised: domain admin, global admin, break-glass, tier 0 service, service, local admin, root,
    network admin, database admin, cloud admin, application admin, vendor or personal admin."""
    n = _norm(v)
    for k, words in (("break-glass", ("break", "emergency")), ("enterprise admin", ("enterprise admin",)), ("domain admin", ("domain admin",)),
                     ("global admin", ("global admin",)), ("tier 0 service", ("tier 0 service", "t0 service")), ("service", ("service", "svc")),
                     ("root", ("root", "unix", "linux")), ("local admin", ("local admin", "local administrator", "windows local")),
                     ("network admin", ("network", "switch", "firewall", "router", "fortigate")), ("database admin", ("database", "sql", "db ", "oracle", "dba")),
                     ("cloud admin", ("cloud", "azure", "aws", "entra")), ("vendor", ("vendor", "supplier", "third")),
                     ("application admin", ("application", "app ")), ("personal admin", ("personal", "admin account", "adm-"))):
        if any(w in n for w in words):
            return k
    return n or "other"


def rotation(v) -> str:
    n = _norm(v)
    if any(w in n for w in ("fail", "error", "denied", "unreachable")):
        return "failed"
    if any(w in n for w in ("success", "ok", "succeeded", "done")):
        return "success"
    return ""


def member_status(v) -> str:
    n = _norm(v)
    if any(w in n for w in ("leaver", "left", "terminated")):
        return "leaver"
    if any(w in n for w in ("disabled", "inactive", "suspended")):
        return "disabled"
    return "active"


@dataclass
class Account:
    name: str
    system: str = ""
    type: str = "other"
    platform: str = ""
    tier: int = 1
    owner: str = ""
    vaulted: bool = False
    safe: str = ""
    auto: bool = False
    days: int | None = None
    rotated: date | None = None
    status: str = ""
    failed_since: date | None = None
    logon: datetime | None = None
    enabled: bool = True
    tested: date | None = None
    purpose: str = ""

    @property
    def key(self) -> str:
        return f"{self.name}@{self.system}" if self.system and "@" not in self.name else self.name


@dataclass
class Checkout:
    time: datetime | None
    account: str
    user: str = ""
    ticket: str = ""
    recorded: bool | None = None
    minutes: float | None = None


@dataclass
class Safe:
    name: str
    tier: int = 1
    owner: str = ""
    reviewed: date | None = None


@dataclass
class Member:
    safe: str
    member: str
    retrieve: bool = True
    status: str = "active"


@dataclass
class Endpoint:
    name: str
    site: str = ""
    user: str = ""
    admins: list[str] = field(default_factory=list)
    laps: bool = False
    laps_set: date | None = None
    epm: bool = False


@dataclass
class Settings:
    organisation: str = "Your organisation"
    review: datetime = field(default_factory=datetime.now)
    rotation_days: int = 30                   # default rotation period when an account has none of its own
    failed_days: int = 3                      # a rotation failing for longer than this is red
    dormant_days: int = 90                    # an enabled privileged account with no logon for this long
    review_days: int = 90                     # every safe's members confirmed by its owner each quarter
    checkout_days: int = 30                   # checkouts looked at for a ticket and a recording
    max_retrievers: int = 5                   # people who can retrieve the passwords of a tier 0 safe
    breakglass_test_days: int = 90            # a break-glass account is tested at least once a quarter
    laps_days: int = 30                       # LAPS password older than this
    password_days: int = 365                  # a password outside the vault older than this
    allowed_local_admins: list = field(default_factory=lambda: ["Administrator", "LAPS-Admin", "WKS-Admins"])
    tier0_types: list = field(default_factory=lambda: sorted(TIER0_TYPES))
    score_amber: float = 90.0
    score_red: float = 75.0
    previous_score: float | None = None
    owners: dict = field(default_factory=lambda: {"pam": "PAM team", "identity": "Identity team", "owners": "Account owners",
                                                  "workplace": "Workplace engineering", "safe": "Safe owners"})


@dataclass
class Data:
    accounts: list[Account]
    checkouts: list[Checkout] = field(default_factory=list)
    safes: list[Safe] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    endpoints: list[Endpoint] = field(default_factory=list)
    settings: Settings = field(default_factory=Settings)
    files: dict = field(default_factory=dict)


def _read(path: Path) -> list[dict]:
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#TYPE")]
    head = lines[0] if lines else ""
    delim = "," if head.count(",") >= head.count(";") else ";"
    return list(csv.DictReader(lines, delimiter=delim))


def _rows(path: Path, aliases: dict) -> list[dict]:
    rows = _read(path)
    fields = list(rows[0].keys()) if rows else []
    lower = {_norm(f): f for f in fields if f}
    pick = {}
    for k, names in aliases.items():
        for n in names:
            if _norm(n) in lower:
                pick[k] = lower[_norm(n)]
                break
    return [{k: str(r.get(col) or "").strip() for k, col in pick.items()} for r in rows]


def _settings(path: Path) -> Settings:
    s = Settings()
    if not path.exists():
        return s
    for k, v in json.loads(path.read_text(encoding="utf-8")).items():
        if k == "review":
            s.review = parse_dt(v) or s.review
        elif k == "owners" and isinstance(v, dict):
            s.owners.update(v)
        elif hasattr(s, k):
            setattr(s, k, v)
    return s


def _tier(v, k: str, tier0: set) -> int:
    m = re.search(r"\d", str(v or ""))
    if m:
        return int(m.group())
    return 0 if k in tier0 else 1


def load(folder: Path) -> Data:
    folder = Path(folder)
    if not (folder / "accounts.csv").exists():
        raise FileNotFoundError(f"{folder / 'accounts.csv'} not found: see docs/data-format.md")
    d = Data(accounts=[], settings=_settings(folder / "settings.json"))
    tier0 = {_norm(x) for x in d.settings.tier0_types}
    for r in _rows(folder / "accounts.csv", ACCOUNT_ALIASES):
        if not r.get("name"):
            continue
        k = kind(r.get("type") or r.get("platform"))
        days = num(r.get("days"))
        d.accounts.append(Account(r["name"], r.get("system", ""), k, r.get("platform", ""), _tier(r.get("tier"), k, tier0), r.get("owner", ""),
                                  yes(r["vaulted"]) if r.get("vaulted") else bool(r.get("safe")), r.get("safe", ""), yes(r.get("auto")),
                                  int(days) if days else None, parse_d(r.get("rotated")), rotation(r.get("status")), parse_d(r.get("failed_since")),
                                  parse_dt(r.get("logon")), not r.get("enabled") or yes(r.get("enabled")), parse_d(r.get("tested")),
                                  r.get("purpose", "")))
    d.files = {"accounts.csv": len(d.accounts)}
    f = folder / "checkouts.csv"
    if f.exists():
        for r in _rows(f, CHECKOUT_ALIASES):
            if r.get("account"):
                d.checkouts.append(Checkout(parse_dt(r.get("time")), r["account"], r.get("user", ""), r.get("ticket", ""),
                                            None if not r.get("recorded") else yes(r["recorded"]), num(r.get("minutes"))))
        d.files["checkouts.csv"] = len(d.checkouts)
    f = folder / "safes.csv"
    if f.exists():
        for r in _rows(f, SAFE_ALIASES):
            if r.get("name"):
                d.safes.append(Safe(r["name"], _tier(r.get("tier"), "", set()), r.get("owner", ""), parse_d(r.get("reviewed"))))
        d.files["safes.csv"] = len(d.safes)
    f = folder / "members.csv"
    if f.exists():
        for r in _rows(f, MEMBER_ALIASES):
            if r.get("safe") and r.get("member"):
                d.members.append(Member(r["safe"], r["member"], not r.get("retrieve") or yes(r["retrieve"]), member_status(r.get("status"))))
        d.files["members.csv"] = len(d.members)
    f = folder / "endpoints.csv"
    if f.exists():
        for r in _rows(f, ENDPOINT_ALIASES):
            if r.get("name"):
                d.endpoints.append(Endpoint(r["name"], r.get("site", ""), r.get("user", ""), items(r.get("admins")), yes(r.get("laps")),
                                            parse_d(r.get("laps_set")), yes(r.get("epm"))))
        d.files["endpoints.csv"] = len(d.endpoints)
    return d
