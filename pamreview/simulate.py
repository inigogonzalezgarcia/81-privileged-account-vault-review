"""The fictional demo: Adventure Works, a made-up bicycle maker with its head office in Madrid, a plant in Zaragoza and an
office in Lisbon, reviewing its privileged accounts on Wednesday 23 December 2026 at 09:00: 101 privileged accounts,
nine safes and their members, the checkouts of the last month and 412 workstations. Everything is fictional: the
company, the people, the systems and the figures. The problems are placed on purpose (see the README)."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

ACC_HEAD = ["Account", "System", "Type", "Tier", "Owner", "InVault", "Safe", "AutoRotate", "RotationDays", "LastRotated", "RotationStatus",
            "FailedSince", "LastLogon", "Enabled", "LastTested", "Purpose"]
CO_HEAD = ["Time", "Account", "User", "Ticket", "Recorded", "Minutes"]
SAFES = [("T0-DomainAdmins", 0, "Identity team", "2026-10-01"), ("T0-Cloud", 0, "Identity team", "2026-11-16"),
         ("T1-WindowsServers", 1, "Infrastructure team", "2026-06-22"), ("T1-Plant", 1, "Plant IT", "2026-11-02"),
         ("T1-Linux", 1, "Infrastructure team", "2026-12-01"), ("T1-Network", 1, "Network team", "2026-09-01"),
         ("T1-Databases", 1, "Database team", "2026-11-20"), ("T1-Applications", 1, "Application owners", ""),
         ("T1-Vendors", 1, "Supplier management", "2026-10-12")]
MEMBERS = [("T0-DomainAdmins", m, "Yes", "Active") for m in ("agarcia", "lruiz", "mortega", "jsanz", "pmoreno", "cvidal", "ifuentes", "Helpdesk-L3",
                                                              "BackupOperators")]
MEMBERS += [("T0-DomainAdmins", "rmarin", "Yes", "Leaver"), ("T0-Cloud", "agarcia", "Yes", "Active"), ("T0-Cloud", "lruiz", "Yes", "Active"),
            ("T0-Cloud", "Identity-Team", "No", "Active"), ("T1-WindowsServers", "Infra-Team", "Yes", "Active"),
            ("T1-WindowsServers", "Helpdesk-L3", "Yes", "Active"), ("T1-Plant", "Plant-IT", "Yes", "Active"), ("T1-Plant", "Infra-Team", "Yes", "Active"),
            ("T1-Linux", "Infra-Team", "Yes", "Active"), ("T1-Network", "Network-Team", "Yes", "Active"), ("T1-Databases", "DBA-Team", "Yes", "Active"),
            ("T1-Applications", "App-Owners", "Yes", "Active"), ("T1-Vendors", "Supplier-Mgmt", "No", "Active"),
            ("T1-Vendors", "ext-tecnimex", "Yes", "Active"), ("T1-Vendors", "ext-dtorres", "Yes", "Disabled")]
SETTINGS = {
    "organisation": "Adventure Works",
    "review": "2026-12-23 09:00",
    "rotation_days": 30,
    "failed_days": 3,
    "dormant_days": 90,
    "review_days": 90,
    "checkout_days": 30,
    "max_retrievers": 5,
    "breakglass_test_days": 90,
    "laps_days": 30,
    "password_days": 365,
    "allowed_local_admins": ["Administrator", "LAPS-Admin", "WKS-Admins"],
    "score_amber": 90.0,
    "score_red": 75.0,
    "previous_score": 51.5,
    "owners": {"pam": "PAM team", "identity": "Identity team", "owners": "Account owners", "workplace": "Workplace engineering", "safe": "Safe owners"},
}
REVIEW = datetime(2026, 12, 23, 9, 0)


def _t(days: float, hour: int = 10, minute: int = 0) -> datetime:
    return (REVIEW - timedelta(days=days)).replace(hour=hour, minute=minute)


def build():
    acc, co = [], []

    def a(name, system, type_, tier, owner, safe="", auto="Yes", days=30, rotated=None, status="Success", failed="", logon=None, enabled="Yes",
          tested="", purpose="", checkout_by=None, ticket=True, recorded="Yes"):
        rotated = rotated or f"{(REVIEW - timedelta(days=3 + len(acc) % 20)):%Y-%m-%d}"
        acc.append([name, system, type_, tier, owner, "Yes" if safe else "No", safe, auto if safe else "", days if safe else "", rotated,
                    status if safe else "", failed, f"{logon:%Y-%m-%d %H:%M}" if logon else "", enabled, tested, purpose])
        if safe and logon and checkout_by and logon >= REVIEW - timedelta(days=30):
            n = len(co)
            co.append([f"{logon - timedelta(minutes=4):%Y-%m-%d %H:%M}", f"{name}@{system}" if system and "@" not in name else name, checkout_by,
                       f"CHG-{3100 + n}" if ticket else "", recorded, 45 + (n * 17) % 120])

    # tier 0: the domain admins (two outside the vault, one signed in with no checkout), the cloud and break-glass accounts, tier 0 services
    for i, (u, who) in enumerate((("adm-agarcia", "agarcia"), ("adm-lruiz", "lruiz"), ("adm-jsanz", "jsanz"))):
        a(u, "ad.adventure-works.example", "Domain admin", 0, "Identity team", "T0-DomainAdmins", days=7, logon=_t(1 + i * 3, 9 + i, 20),
          checkout_by=who, recorded="No" if u == "adm-jsanz" else "Yes")
    a("adm-mortega", "ad.adventure-works.example", "Domain admin", 0, "Identity team", "T0-DomainAdmins", days=7, logon=_t(4, 2, 14))
    co.append([f"{_t(12, 16, 5):%Y-%m-%d %H:%M}", "adm-mortega@ad.adventure-works.example", "mortega", "CHG-3090", "Yes", 60])
    a("adm-pmoreno", "ad.adventure-works.example", "Domain admin", 0, "Identity team", rotated="2026-09-14", logon=_t(2, 11, 40), purpose="AD upgrade project")
    a("adm-cvidal", "ad.adventure-works.example", "Domain admin", 0, "Identity team", rotated="2025-06-03", logon=_t(9, 17, 5), purpose="AD upgrade project")
    for u, who in (("ga-agarcia@adventure-works.example", "agarcia"), ("ga-lruiz@adventure-works.example", "lruiz")):
        a(u, "Entra ID", "Global admin", 0, "Identity team", "T0-Cloud", days=7, logon=_t(5 if who == "agarcia" else 8, 12, 30), checkout_by=who)
    a("bg-01@adventure-works.example", "Entra ID", "Break-glass", 0, "Identity team", "T0-Cloud", auto="No", days=90, rotated="2026-10-02",
      tested="2026-10-02")
    a("bg-02@adventure-works.example", "Entra ID", "Break-glass", 0, "Identity team", rotated="2026-03-11", tested="2026-03-11",
      purpose="on paper in the office safe")
    a("svc-backup", "ad.adventure-works.example", "Tier 0 service", 0, "Infrastructure team", "T0-DomainAdmins", auto="No", days=90,
      rotated="2024-02-19", logon=_t(0.4, 1, 0), purpose="backup jobs, member of Domain Admins")
    a("svc-adsync", "ad.adventure-works.example", "Tier 0 service", 0, "Identity team", "T0-DomainAdmins", days=90, rotated="2026-11-30",
      logon=_t(0.1, 8, 50))
    a("svc-pki", "ad.adventure-works.example", "Tier 0 service", 0, "Identity team", "T0-DomainAdmins", days=90, rotated="2026-10-28", logon=_t(1, 3, 0))
    # tier 1: Windows servers in Madrid, the plant servers whose rotation fails, Linux, network, databases, applications, vendors, services
    for i in range(24):
        a("Administrator", f"MAD-SRV-{i + 1:02d}", "Local admin", 1, "Infrastructure team", "T1-WindowsServers",
          logon=_t(2 + i % 25, 10 + i % 7, 5) if i % 3 == 0 else None if i % 3 == 1 else _t(40 + i, 11, 0),
          checkout_by=("agarcia", "lruiz", "ifuentes")[i % 3], ticket=i not in (3, 9))
    for i in range(7):
        a("Administrator", f"ZAZ-SRV-{i + 1:02d}", "Local admin", 1, "Plant IT", "T1-Plant", rotated="2026-11-02", status="Failed", failed="2026-12-02",
          logon=_t(50 + i, 9, 0))
    for i in range(12):
        safe = "T1-Linux" if i < 3 else ""
        a("root", f"{'MAD-LNX' if i < 3 else 'ZAZ-MES'}-{i + 1:02d}", "Root", 1, "Infrastructure team" if i < 3 else "Plant IT", safe,
          rotated=None if i < 3 else "2025-04-22" if i < 7 else "2026-07-01", logon=_t(6 + i, 14, 10) if i < 3 else _t(3 + i, 7, 30),
          checkout_by="ifuentes" if i < 3 else None)
    for i, dev in enumerate(("MAD-FW-01", "MAD-FW-02", "ZAZ-FW-01", "LIS-FW-01", "MAD-SW-CORE-01", "MAD-SW-CORE-02", "MAD-SW-01", "MAD-SW-02",
                             "MAD-SW-03", "ZAZ-SW-CORE-01", "ZAZ-SW-01", "ZAZ-SW-02", "MAD-WLC-01", "MAD-LB-01")):
        a("admin", dev, "Network admin", 1, "Network team", "T1-Network", logon=_t(5 + i * 2, 18, 30) if i % 2 == 0 else _t(60, 10, 0),
          checkout_by="nvega", ticket=i not in (2, 6))
    for i in range(4):
        a("manager", f"LIS-SW-{i + 1:02d}", "Network admin", 1, "Network team", rotated="2023-11-08", logon=_t(70 + i, 10, 0))
    for i in range(6):
        failing = i in (4, 5)
        a("sa", f"MAD-SQL-{i + 1:02d}", "Database admin", 1, "Database team", "T1-Databases", status="Failed" if failing else "Success",
          failed="2026-12-22" if failing else "", logon=_t(3 + i * 4, 21, 0) if i < 3 else _t(95 + i, 10, 0), checkout_by="dlopez", ticket=i != 1)
    for i, (app, auto) in enumerate((("erp-admin", "No"), ("mes-admin", "No"), ("hr-admin", "Yes"), ("crm-admin", "Yes"), ("wms-admin", "No"),
                                     ("bi-admin", "Yes"), ("intranet-admin", "Yes"), ("plm-admin", "Yes"))):
        a(app, app.replace("-admin", "") + ".adventure-works.example", "Application admin", 1, "Application owners", "T1-Applications", auto=auto,
          rotated="2025-10-01" if auto == "No" else None, logon=_t(7 + i * 3, 15, 0), checkout_by="rcastro")
    for i, (v, owner, last) in enumerate((("ext-tecnimex-01", "Plant IT", 3), ("ext-tecnimex-02", "Plant IT", 210), ("ext-dtorres", "", 190),
                                          ("ext-printfleet", "Facilities", 12), ("ext-erpsupport", "Application owners", 6))):
        a(v, "vpn.adventure-works.example", "Vendor", 1, owner, "T1-Vendors", logon=_t(last, 10, 30),
          checkout_by="ext-tecnimex" if "tecnimex" in v else "rcastro", ticket=v != "ext-tecnimex-01")
    for i, (svc, owner) in enumerate((("svc-erp-batch", "Application owners"), ("svc-mes-sync", "Plant IT"), ("svc-print", ""), ("svc-scan", ""),
                                      ("svc-monitoring", "Infrastructure team"), ("svc-reporting", "Application owners"))):
        a(svc, "ad.adventure-works.example", "Service", 1, owner, "T1-WindowsServers", days=90, logon=_t(0.2, 6, 0))
    for u in ("adm-jprieto", "adm-sgomez"):
        a(u, "ad.adventure-works.example", "Personal admin", 1, "Infrastructure team", "T1-WindowsServers", logon=_t(130, 12, 0), purpose="changed role")
    # two more tickets missing on the tier 0 checkouts, and two tier 0 sessions not recorded
    co.append([f"{_t(15, 19, 40):%Y-%m-%d %H:%M}", "adm-jsanz@ad.adventure-works.example", "jsanz", "", "No", 35])
    co.append([f"{_t(22, 8, 10):%Y-%m-%d %H:%M}", "adm-jsanz@ad.adventure-works.example", "jsanz", "", "Yes", 20])
    co.append([f"{_t(18, 13, 0):%Y-%m-%d %H:%M}", "adm-lruiz@ad.adventure-works.example", "lruiz", "", "No", 50])
    co.sort(key=lambda r: r[0])
    return acc, co


def endpoints():
    rows = []
    for site, code, n in (("Madrid HQ", "MAD", 260), ("Zaragoza plant", "ZAZ", 110), ("Lisbon office", "LIS", 42)):
        for i in range(n):
            admins = ["Administrator", "LAPS-Admin", "WKS-Admins"]
            epm = "No"
            if code == "ZAZ" and i < 22:
                admins.append(f"AW\\eng{i + 1:02d}")
                epm = "Yes" if i < 8 else "No"
            if code == "MAD" and i < 16:
                admins.append(f"AW\\dev{i + 1:02d}")
            laps, laps_set = "Yes", f"{(REVIEW - timedelta(days=1 + i % 25)):%Y-%m-%d}"
            if code == "LIS" and i < 27:
                laps, laps_set = "No", ""
            if code == "MAD" and i in (100, 140, 200):
                laps_set = "2026-09-30"
            rows.append([f"AW-{code}-{i + 1:04d}", site, ";".join(admins), laps, laps_set, epm])
    return rows


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def write(folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    acc, co = build()
    _csv(folder / "accounts.csv", ACC_HEAD, acc)
    _csv(folder / "checkouts.csv", CO_HEAD, co)
    _csv(folder / "safes.csv", ["Safe", "Tier", "Owner", "LastReview"], SAFES)
    _csv(folder / "members.csv", ["Safe", "Member", "Retrieve", "Status"], MEMBERS)
    _csv(folder / "endpoints.csv", ["Device", "Site", "LocalAdmins", "LAPS", "LAPSRotated", "EPM"], endpoints())
    (folder / "settings.json").write_text(json.dumps(SETTINGS, indent=2) + "\n", encoding="utf-8")
