# Data format

Put the files in one folder and run `python -m pamreview review <folder>`. Only `accounts.csv` is required. Column
names are forgiving (the alternatives in `pamreview/model.py` are accepted, any order, comma or semicolon, UTF-8 or
UTF-16). Dates: `2026-12-23`, `2026-12-23 09:00` or `23/12/2026 09:00`.

## accounts.csv (required)

One row per privileged account, in the vault or not.

| Column | Example | Notes |
|---|---|---|
| `Account`, `System` | `adm-agarcia`, `ad.example.com` | The account is identified as `Account@System` (or the account alone if it already has an `@`) |
| `Type` | `Domain admin`, `Global admin`, `Break-glass`, `Tier 0 service`, `Service`, `Local admin`, `Root`, `Network admin`, `Database admin`, `Application admin`, `Vendor`, `Personal admin` | Free text is mapped to one of these |
| `Tier` | `0`, `1`, `2` | Empty: tier 0 for the tier 0 types, tier 1 otherwise |
| `Owner` | `Identity team` | Who answers for it |
| `InVault`, `Safe` | `Yes`, `T0-DomainAdmins` | Without `InVault`, an account with a safe counts as vaulted |
| `AutoRotate`, `RotationDays` | `Yes`, `7` | Empty days: `rotation_days` |
| `LastRotated` | `2026-12-20` | Last change by the vault, or `PasswordLastSet` for an account outside it |
| `RotationStatus`, `FailedSince` | `Failed`, `2026-12-02` | |
| `LastLogon` | `2026-12-22 10:00` | From the directory or the system |
| `Enabled`, `LastTested`, `Purpose` | | `LastTested`: break-glass accounts |

## checkouts.csv

`Time`, `Account` (as `Account@System`), `User`, `Ticket` (or the reason), `Recorded` (Yes/No), `Minutes`.
A logon of a vaulted account used by people counts as covered when it falls between 15 minutes before a checkout and
the end of it (or 8 hours, whichever is longer). Service accounts are not checked: they sign in by themselves.

## safes.csv and members.csv

`safes.csv`: `Safe`, `Tier`, `Owner`, `LastReview`. `members.csv`: `Safe`, `Member`, `Retrieve` (Yes/No), `Status`
(`Active`, `Disabled`, `Leaver`), from HR or the directory.

## endpoints.csv

`Device`, `Site`, `LocalAdmins` (`;`-separated), `LAPS` (Yes/No), `LAPSRotated`, `EPM` (Yes when the device has
elevation rules). Members of `allowed_local_admins` are expected; anyone else is a user with admin rights.

## settings.json

| Setting | Default | Meaning |
|---|---|---|
| `organisation`, `review` | | Name and the date and time of the review |
| `rotation_days` | 30 | Rotation period when an account has none |
| `failed_days` | 3 | A rotation failing for longer is red |
| `dormant_days` | 90 | Accounts held by people unused for this long |
| `review_days` | 90 | Every safe's members confirmed this often |
| `checkout_days` | 30 | The window for checkouts and logons |
| `max_retrievers` | 5 | Members who can retrieve the passwords of a tier 0 safe |
| `breakglass_test_days` | 90 | Every break-glass account tested this often |
| `laps_days`, `password_days` | 30, 365 | LAPS password age; age of a password outside the vault worth naming |
| `allowed_local_admins` | Administrator, LAPS-Admin, WKS-Admins | Expected members of the local Administrators group |
| `tier0_types` | domain, enterprise and global admin, break-glass, tier 0 service | Default tier 0 when `Tier` is empty |
| `score_amber`, `score_red`, `previous_score` | 90, 75 | |
| `owners` | | Who each kind of finding goes to |

## Rules

| Code | Red when | Otherwise |
|---|---|---|
| NOT-VAULTED | a tier 0 account is outside the vault | amber |
| NO-OWNER, DORMANT, BREAKGLASS-TEST | | amber |
| ROTATION-FAILED | failing for more than `failed_days`, or a tier 0 account | amber |
| ROTATION-OFF | a tier 0 account | amber: automatic rotation off (not for break-glass), or overdue twice its period |
| DIRECT-LOGON | always | |
| CHECKOUT-NO-TICKET, NOT-RECORDED | | amber (recording: tier 0 only) |
| SAFE-LEAVER | always | |
| SAFE-NO-REVIEW, SAFE-WIDE | | amber |
| LOCAL-ADMIN, NO-LAPS | | amber, per site |

The **score** is the share of privileged accounts with no finding. The result is red with any red finding or a score
below `score_red`, amber with any amber finding or a score below `score_amber`, and green otherwise.
