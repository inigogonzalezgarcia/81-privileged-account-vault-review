# Exporting from CyberArk, the directory and the workstations

## The vault

`scripts/export_cyberark.py` reads the PVWA REST API with GET requests only:

| Data | Endpoint |
|---|---|
| Accounts, their safe, platform and automatic management | `API/Accounts` |
| Safes | `API/Safes` |
| Members and their retrieve permission | `API/Safes/{safe}/Members` |

The session token is read from `PVWA_TOKEN` and never written to disk. Use a user with audit (read-only) rights on the
safes. The platform goes in `Type`: map your platform IDs to the account types once. Add `Tier`, `Owner` and the
safes' `LastReview`, and the members' `Status` from HR or the directory.

**Checkouts:** export the activity report of the period from the PVWA (Reports, the activities of the safes), or the
vault's events from the SIEM, with the time, the account, the user, the reason and whether the session was recorded.

ManageEngine Password Manager Pro and other vaults export the same fields (resources, accounts, password age, password
reset status, access requests); map their columns to `accounts.csv` and `checkouts.csv`.

## The directory

`scripts/Get-PrivilegedAD.ps1` lists the members of the privileged groups with their last logon and password age:
it fills `LastLogon` and finds the accounts outside the vault.

## The workstations

`scripts/Get-LocalAdmins.ps1` writes one line per device with the members of the local Administrators group and whether
Windows LAPS has rotated its password (from the LAPS event log; check the event IDs on your build). Run it as an Intune
remediation with only a detection script, and collect the lines into `endpoints.csv`.

None of the scripts has been run against every version: compare a few rows with the vault and the directory before
relying on them.
