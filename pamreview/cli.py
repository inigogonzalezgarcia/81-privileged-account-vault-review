"""Command line: `demo` writes the fictional Adventure Works data to sample_data/ and builds the outputs; `review` runs
on your own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import pl, review, summary
from .model import load

OUTPUTS = ("report.html", "vault-pack.md", "accounts.csv", "onboarding.csv", "safes.csv", "checkouts.csv", "workstations.csv", "findings.csv",
           "actions.csv")


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · Privileged account vault review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "vault-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    report.write_csv(out / "accounts.csv", rv.accounts, ["account", "system", "type", "tier", "owner", "in_vault", "safe", "auto_rotate", "last_rotated",
                                                         "rotation", "last_logon", "last_checkout", "enabled", "findings"])
    report.write_csv(out / "onboarding.csv", rv.onboarding, ["account", "system", "type", "tier", "owner", "suggested_safe", "rotate_every_days",
                                                             "password_last_set", "priority"])
    report.write_csv(out / "safes.csv", rv.safes, ["safe", "tier", "owner", "last_review", "accounts", "members", "can_retrieve", "leavers", "findings"])
    report.write_csv(out / "checkouts.csv", rv.checkouts, ["time", "account", "tier", "user", "ticket", "recorded", "minutes", "flags"])
    report.write_csv(out / "workstations.csv", rv.sites, ["site", "workstations", "users_local_admin", "with_epm", "no_laps"])
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    return summary(d, rv)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pamreview", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with accounts.csv, and optionally checkouts.csv, safes.csv, members.csv, endpoints.csv and settings.json")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
            sm = run(a.data, a.out)
        else:
            sm = run(a.data, a.out, a.title)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{sm['status']}: {sm['score']} % of the accounts with nothing to fix ({sm['clean']} of {sm['items']}), {pl(sm['outside'], 'account')} outside "
          f"the vault, {pl(sm['failing'], 'rotation')} failing, {pl(sm['direct'], 'logon')} with no checkout, {pl(sm['leavers'], 'leaver')} in the safes, "
          f"{sm['local_admin']} of {sm['workstations']} workstations with users as local admins, {sm['red']} red and {sm['amber']} amber findings, "
          f"{pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: {', '.join(OUTPUTS)}")
    return 0
