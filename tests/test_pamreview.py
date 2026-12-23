import csv
import json
from pathlib import Path

from pamreview import simulate
from pamreview.checks import review, summary
from pamreview.cli import main, run
from pamreview.model import items, kind, load, member_status, parse_dt, rotation

ACC = ["Account", "System", "Type", "Tier", "Owner", "InVault", "Safe", "AutoRotate", "RotationDays", "LastRotated", "RotationStatus", "FailedSince",
       "LastLogon", "Enabled", "LastTested", "Purpose"]


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def acct(**kw) -> dict:
    r = {"Account": "adm-x", "System": "ad.example", "Type": "Domain admin", "Tier": 0, "Owner": "Identity", "InVault": "Yes", "Safe": "T0",
         "AutoRotate": "Yes", "RotationDays": 7, "LastRotated": "2026-12-20", "RotationStatus": "Success", "FailedSince": "",
         "LastLogon": "2026-12-22 10:00", "Enabled": "Yes", "LastTested": "", "Purpose": ""}
    r.update(kw)
    return r


CO = [("2026-12-22 09:56", "adm-x@ad.example", "ana", "CHG-1", "Yes", 60)]


def write(tmp: Path, accounts=None, checkouts=None, safes=None, members=None, endpoints=None, settings=None) -> Path:
    for f in tmp.glob("*.csv"):
        f.unlink()
    rs = accounts or [acct()]
    _csv(tmp / "accounts.csv", ACC, [[r[k] for k in ACC] for r in rs])
    _csv(tmp / "checkouts.csv", ["Time", "Account", "User", "Ticket", "Recorded", "Minutes"], CO if checkouts is None else checkouts)
    _csv(tmp / "safes.csv", ["Safe", "Tier", "Owner", "LastReview"], safes or [("T0", 0, "Identity", "2026-12-01")])
    _csv(tmp / "members.csv", ["Safe", "Member", "Retrieve", "Status"], members or [("T0", "ana", "Yes", "Active")])
    if endpoints:
        _csv(tmp / "endpoints.csv", ["Device", "Site", "LocalAdmins", "LAPS", "LAPSRotated", "EPM"], endpoints)
    st = {"organisation": "Test", "review": "2026-12-23 09:00"}
    st.update(settings or {})
    (tmp / "settings.json").write_text(json.dumps(st), encoding="utf-8")
    return tmp


def codes(rv) -> set:
    return {f.code for f in rv.findings}


def test_parsing():
    assert kind("Domain admin") == "domain admin" and kind("Break-glass") == "break-glass" and kind("svc account") == "service"
    assert kind("Linux root") == "root" and kind("FortiGate admin") == "network admin" and kind("SQL sa") == "database admin"
    assert rotation("Failure: unreachable") == "failed" and rotation("success") == "success" and rotation("") == ""
    assert member_status("Leaver") == "leaver" and member_status("Disabled") == "disabled" and member_status("") == "active"
    assert items("a; b|c") == ["a", "b", "c"] and parse_dt("23/12/2026 09:00").hour == 9


def test_clean_vault_has_no_findings(tmp_path):
    rv = review(load(write(tmp_path)))
    assert rv.findings == [] and rv.score == 100.0 and rv.status == "GREEN"


def test_outside_the_vault_owner_and_dormant(tmp_path):
    rv = review(load(write(tmp_path, [acct(), acct(Account="adm-y", InVault="No", Safe="", LastRotated="2024-01-01"),
                                      acct(Account="root", System="LNX-01", Type="Root", Tier=1, InVault="No", Safe="", LastLogon=""),
                                      acct(Account="ext-a", Type="Vendor", Tier=1, Owner="", LastLogon="2026-06-01 10:00")])))
    sev = {(f.code, f.subject): f.severity for f in rv.findings}
    assert sev[("NOT-VAULTED", "domain admin")] == "RED" and sev[("NOT-VAULTED", "root")] == "AMBER"
    assert "older than 365 days" in next(f.text for f in rv.findings if f.subject == "domain admin")
    assert ("NO-OWNER", "Accounts") in sev and ("DORMANT", "Accounts") in sev
    assert [r["account"] for r in rv.onboarding] == ["adm-y", "root"] and rv.onboarding[0]["rotate_every_days"] == 7


def test_rotation_failed_and_off(tmp_path):
    rv = review(load(write(tmp_path, [acct(), acct(Account="a1", System="S1", Type="Local admin", Tier=1, Safe="T1", RotationStatus="Failed",
                                                   FailedSince="2026-12-01", LastLogon=""),
                                      acct(Account="a2", System="S2", Type="Local admin", Tier=1, Safe="T2", RotationStatus="Failed",
                                           FailedSince="2026-12-22", LastLogon=""),
                                      acct(Account="svc", Type="Tier 0 service", AutoRotate="No", LastRotated="2024-02-01"),
                                      acct(Account="bg", Type="Break-glass", AutoRotate="No", RotationDays=90, LastRotated="2026-10-01", LastLogon="")])))
    sev = {(f.code, f.subject): f for f in rv.findings}
    assert sev[("ROTATION-FAILED", "T1")].severity == "RED" and sev[("ROTATION-FAILED", "T2")].severity == "AMBER"
    off = sev[("ROTATION-OFF", "Vault")]
    assert off.severity == "RED" and "svc@ad.example" in off.text and "bg@" not in off.text


def test_logon_with_no_checkout(tmp_path):
    rv = review(load(write(tmp_path, [acct(), acct(Account="adm-z", LastLogon="2026-12-19 02:14")],
                           checkouts=CO + [("2026-12-11 16:00", "adm-z@ad.example", "z", "CHG-2", "Yes", 60)])))
    f = next(f for f in rv.findings if f.code == "DIRECT-LOGON")
    assert f.subject == "adm-z@ad.example" and "Sat 19 Dec at 02:14" in f.text and "11 Dec" in f.text and f.severity == "RED"


def test_checkouts_ticket_and_recording(tmp_path):
    co = CO + [("2026-12-20 10:00", "adm-x@ad.example", "ana", "", "No", 30), ("2026-11-01 10:00", "adm-x@ad.example", "ana", "", "No", 30)]
    rv = review(load(write(tmp_path, checkouts=co)))
    sev = {f.code: f for f in rv.findings}
    assert "1 checkout in the last 30 days" in sev["CHECKOUT-NO-TICKET"].text and "1 tier 0 session" in sev["NOT-RECORDED"].text
    assert [c["flags"] for c in rv.checkouts] == ["no ticket; not recorded", ""]


def test_safes(tmp_path):
    members = [("T0", m, "Yes", "Active") for m in "abcdef"] + [("T0", "old", "Yes", "Leaver")]
    rv = review(load(write(tmp_path, safes=[("T0", 0, "Identity", "2026-06-01")], members=members)))
    sev = {f.code: f for f in rv.findings}
    assert sev["SAFE-LEAVER"].severity == "RED" and "old (leaver)" in sev["SAFE-LEAVER"].text
    assert "6 members can retrieve" in sev["SAFE-WIDE"].text and "01 Jun 2026" in sev["SAFE-NO-REVIEW"].text
    assert rv.safes[0]["can_retrieve"] == 6 and rv.safes[0]["leavers"] == 1


def test_breakglass_test(tmp_path):
    rv = review(load(write(tmp_path, [acct(), acct(Account="bg@x.example", System="Entra ID", Type="Break-glass", AutoRotate="No", RotationDays=90,
                                                   LastRotated="2026-10-01", LastLogon="", LastTested="2026-03-11")])))
    assert codes(rv) == {"BREAKGLASS-TEST"} and rv.findings[0].subject == "bg@x.example"


def test_workstations(tmp_path):
    eps = [("PC1", "HQ", "Administrator;LAPS-Admin;AW\\dev1", "Yes", "2026-12-20", "Yes"), ("PC2", "HQ", "Administrator", "No", "", "No"),
           ("PC3", "HQ", "Administrator", "Yes", "2026-09-01", "No"), ("PC4", "HQ", "Administrator", "Yes", "2026-12-21", "No")]
    rv = review(load(write(tmp_path, endpoints=eps)))
    sev = {f.code: f for f in rv.findings}
    assert "1 workstation of 4" in sev["LOCAL-ADMIN"].text and "1 of them already" in sev["LOCAL-ADMIN"].text
    assert "PC2, PC3" in sev["NO-LAPS"].text and rv.sites[0] == {"site": "HQ", "workstations": 4, "users_local_admin": 1, "with_epm": 1, "no_laps": 2}
    assert rv.score == 100.0 and rv.status == "AMBER"


def test_score_status_and_decisions(tmp_path):
    rv = review(load(write(tmp_path, [acct(), acct(Account="adm-y", InVault="No", Safe="")])))
    assert rv.score == 50.0 and rv.status == "RED" and rv.decisions[0]["decision"] == "Close the access nobody should have, today"


def test_other_column_names(tmp_path):
    (tmp_path / "accounts.csv").write_text("UserName;Address;Platform type;Level;Responsible;SafeName;CPM;lastModifiedTime;CPMStatus;Last logon\n"
                                           "adm-q;ad.example;Domain admin;0;Identity;T0;Yes;2026-12-20;success;22/12/2026 10:00\n", encoding="utf-8")
    (tmp_path / "checkouts.csv").write_text("When,Target account,RequestedBy,Reason,SessionRecorded,Duration\n"
                                            "2026-12-22 09:58,adm-q@ad.example,ana,CHG-9,Yes,30\n", encoding="utf-8")
    d = load(tmp_path)
    a = d.accounts[0]
    assert (a.name, a.type, a.tier, a.vaulted, a.safe, a.auto, a.status) == ("adm-q", "domain admin", 0, True, "T0", True, "success")
    assert review(d).findings == []


def test_demo_end_to_end(tmp_path):
    simulate.write(tmp_path / "data")
    sm = run(tmp_path / "data", tmp_path / "out")
    assert (sm["status"], sm["score"], sm["clean"], sm["items"], sm["vaulted"], sm["tier0"]) == ("RED", 56.4, 57, 101, 85, 13)
    assert (sm["outside"], sm["failing"], sm["direct"], sm["leavers"], sm["local_admin"], sm["red"], sm["amber"], sm["decisions"]) == \
        (16, 9, 1, 2, 38, 7, 16, 6)
    for f in ("report.html", "vault-pack.md", "accounts.csv", "onboarding.csv", "safes.csv", "checkouts.csv", "workstations.csv", "findings.csv",
              "actions.csv"):
        assert (tmp_path / "out" / f).stat().st_size > 100
    assert main(["review", str(tmp_path / "data"), "--out", str(tmp_path / "o2")]) == 0
    assert main(["review", str(tmp_path / "missing")]) == 2


def test_demo_is_deterministic(tmp_path):
    simulate.write(tmp_path / "a")
    simulate.write(tmp_path / "b")
    for f in ("accounts.csv", "checkouts.csv", "safes.csv", "members.csv", "endpoints.csv", "settings.json"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
