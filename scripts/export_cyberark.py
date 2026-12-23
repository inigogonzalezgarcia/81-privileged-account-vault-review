"""Read-only export from CyberArk (PVWA REST API) to accounts.csv, safes.csv and members.csv.

Reads every account with its safe, platform and the state of its automatic management (enabled, last change, status),
every safe and its members with their retrieve permission. It only sends GET requests.

    export PVWA_URL=https://pvwa.example.com
    export PVWA_TOKEN=...        # a session token from a logon of a user with read-only audit rights on the safes
    python scripts/export_cyberark.py --out data/

Then add Tier and Owner (or keep them in the safe names and account properties), the last logons from
Get-PrivilegedAD.ps1, the safes' last review dates, and the checkouts from the PVWA activity report
(docs/cyberark-export.md). Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def get(base: str, path: str, token: str) -> list[dict]:
    """Every page of a PVWA collection."""
    out, url = [], f"{base}/PasswordVault/{path}"
    while url:
        req = urllib.request.Request(url, headers={"Authorization": token, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            body = json.load(r)
        out += body.get("value", [])
        nxt = body.get("nextLink")
        url = f"{base}/PasswordVault/{nxt}" if nxt else None
    return out


def ts(v) -> str:
    return datetime.fromtimestamp(int(v), timezone.utc).strftime("%Y-%m-%d %H:%M") if v else ""


def write(path: Path, head: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path("data"))
    a = p.parse_args(argv)
    base, token = os.environ.get("PVWA_URL", "").rstrip("/"), os.environ.get("PVWA_TOKEN")
    if not base or not token:
        print("error: set PVWA_URL and PVWA_TOKEN (a session token with read-only rights)", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    accounts = get(base, "API/Accounts?limit=1000", token)
    rows = []
    for x in accounts:
        sm = x.get("secretManagement") or {}
        rows.append([x.get("userName") or x.get("name", ""), x.get("address", ""), x.get("platformId", ""), "", "", "Yes", x.get("safeName", ""),
                     "Yes" if sm.get("automaticManagementEnabled") else "No", "", ts(sm.get("lastModifiedTime"))[:10], sm.get("status", ""), "", "", "Yes",
                     "", sm.get("manualManagementReason", "")])
    write(a.out / "accounts.csv", ["Account", "System", "Type", "Tier", "Owner", "InVault", "Safe", "AutoRotate", "RotationDays", "LastRotated",
                                   "RotationStatus", "FailedSince", "LastLogon", "Enabled", "LastTested", "Purpose"], rows)
    safes = get(base, "API/Safes?limit=1000", token)
    write(a.out / "safes.csv", ["Safe", "Tier", "Owner", "LastReview"], [[s.get("safeName", ""), "", "", ""] for s in safes])
    members = []
    for s in safes:
        sid = urllib.parse.quote(s.get("safeUrlId") or s.get("safeName", ""))
        for m in get(base, f"API/Safes/{sid}/Members?limit=1000", token):
            perm = m.get("permissions") or {}
            members.append([s.get("safeName", ""), m.get("memberName", ""), "Yes" if perm.get("retrieveAccounts") else "No", "Active"])
    write(a.out / "members.csv", ["Safe", "Member", "Retrieve", "Status"], members)
    print(f"{len(rows)} accounts, {len(safes)} safes and {len(members)} safe members to {a.out}/")
    print("The platform goes in Type: map it to the account type, and fill in Tier, Owner, LastReview and the member status "
          "(docs/cyberark-export.md).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
