# Privileged Account Vault Review

The question for the monthly review of privileged access: which admin accounts are still outside the vault, which
passwords in it are not really being rotated, who signed in without checking a password out, and who can still open the
safes? It reads every privileged account with its safe, rotation and last logon, the checkouts of the month, the safes
and their members, and the local administrators of every workstation, and puts together:

- **Vault coverage:** privileged accounts outside the vault (tier 0 first), accounts with no owner, accounts held by people that nobody uses, and break-glass accounts not tested.
- **Rotation:** rotations that fail, and accounts whose automatic rotation is switched off or overdue.
- **Use and checkouts:** logons with no checkout behind them, which means someone knows the password; checkouts with no ticket; tier 0 sessions not recorded.
- **Who can open the safes:** leavers and disabled users still in a safe, safes nobody has reviewed this quarter, tier 0 safes too many people can retrieve from.
- **Workstation admin rights:** users who are local administrators of their own device, and devices with no LAPS.

Every finding has an owner and a due date, the share of accounts with nothing to fix is the **score**, the choices
(close the access nobody should have, fix the rotations, bring the rest into the vault, make every checkout traceable,
review the safes, take local admin rights off the users) become **decisions**, `onboarding.csv` lists the accounts to
bring into the vault with a safe and a rotation period, and `vault-pack.md` is the page for the review.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A read-only exporter reads the
accounts, safes and members from the CyberArk PVWA REST API, two PowerShell scripts read the privileged groups of
Active Directory and the local administrators of each workstation, and [docs/cyberark-export.md](docs/cyberark-export.md)
explains them.

It sits next to [69-pim-role-activation-review](https://github.com/inigogonzalezgarcia/69-pim-role-activation-review),
for the admin roles of Microsoft 365 and Entra ID,
[37-iam-access-review](https://github.com/inigogonzalezgarcia/37-iam-access-review), for the access reviews of
applications and groups, and [62-conditional-access-policy-review](https://github.com/inigogonzalezgarcia/62-conditional-access-policy-review),
for the policies admins sign in under.

![Report generated from the demo data](docs/report.webp)

## Why

A vault is bought to hold the privileged passwords, and a year later it holds most of them. The monthly review usually
finds the same things:

- two domain admin accounts created for a project in the autumn were never onboarded, and one still has the password it was given in 2025;
- a domain admin account signed in at two in the morning on a Saturday, and the last checkout of its password was eight days earlier;
- the vault has not been able to change the passwords of the plant servers since a firewall change three weeks ago;
- the backup service account, a member of Domain Admins, has had automatic rotation switched off since 2024 "because the jobs failed";
- someone who has left the company can still retrieve the domain admin passwords.

The review reads all of it together, and turns it into a short list of decisions. The limits are in
`settings.json`; the rules are in `pamreview/checks.py`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Vault coverage | NOT-VAULTED | Privileged accounts outside the vault | RED for tier 0 |
| Vault coverage | NO-OWNER | No owner | AMBER |
| Vault coverage | DORMANT | Held by people and unused for 90 days | AMBER |
| Vault coverage | BREAKGLASS-TEST | Break-glass account not tested in 90 days | AMBER |
| Rotation | ROTATION-FAILED | The vault cannot change the password | RED after 3 days, or for tier 0 |
| Rotation | ROTATION-OFF | Automatic rotation off, or overdue twice its period | RED for tier 0 |
| Use and checkouts | DIRECT-LOGON | A logon with no checkout behind it | RED |
| Use and checkouts | CHECKOUT-NO-TICKET | Checkouts with no ticket or reason | AMBER |
| Use and checkouts | NOT-RECORDED | Tier 0 sessions not recorded | AMBER |
| Who can open the safes | SAFE-LEAVER | Leavers or disabled users still in a safe | RED |
| Who can open the safes | SAFE-NO-REVIEW | Members not reviewed in 90 days | AMBER |
| Who can open the safes | SAFE-WIDE | More than 5 people can retrieve tier 0 passwords | AMBER |
| Workstation admin rights | LOCAL-ADMIN | Users who are local administrators | AMBER |
| Workstation admin rights | NO-LAPS | No LAPS, or a LAPS password older than 30 days | AMBER |

The limits are this tool's example of an organisation's own, not a standard. [docs/data-format.md](docs/data-format.md)
has every rule, column, setting and how the score is calculated.

## Outputs

| File | What |
|---|---|
| `report.html` | Score with its trend, tiles, decisions, every finding by area, the safes and the accounts to act on |
| `vault-pack.md` | One page for the review: result, decisions, red and amber findings, safes, workstations, headlines |
| `accounts.csv` | Every privileged account with its type, tier, owner, safe, rotation, last logon, last checkout and findings |
| `onboarding.csv` | The accounts to bring into the vault, with a suggested safe, a rotation period and a priority |
| `safes.csv` | Each safe with its owner, last review, accounts, members, how many can retrieve, leavers and findings |
| `checkouts.csv` | The checkouts of the period, flagged when they have no ticket or a tier 0 session was not recorded |
| `workstations.csv` | Each site with its workstations, users as local admins, devices with elevation rules and devices with no LAPS |
| `findings.csv`, `actions.csv` | Every finding with severity, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/81-privileged-account-vault-review.git
cd 81-privileged-account-vault-review
python -m pamreview demo
```

Open `output/report.html` and `output/vault-pack.md`.

### The demo data

The demo is a made-up bicycle maker, Adventure Works, with its head office in Madrid, a plant in Zaragoza and an office
in Lisbon, reviewing its privileged accounts on Wednesday 23 December 2026 at 09:00: 101 privileged accounts (13 of them
tier 0), nine safes and their members, 41 checkouts in the last month and 412 workstations.

Everything is fictional: the company, the people, the systems and the figures. The problems are placed on purpose:

- **Tier 0:** a domain admin account signed in on Saturday at 02:14 and the last checkout of its password was on 11 December; two domain admin accounts from an Active Directory project are outside the vault, one with a password from June 2025; the second break-glass account is on paper in the office safe, last tested in March; the backup service account, a member of Domain Admins, has not been rotated since February 2024.
- **Rotation:** the vault has not been able to change the local Administrator passwords of the seven plant servers since 2 December; two SQL Server `sa` accounts started failing yesterday.
- **Outside the vault:** the root accounts of nine plant MES servers and the manager accounts of four Lisbon switches, four of them with passwords from 2023.
- **The safes:** a leaver can still retrieve the domain admin passwords, a disabled supplier is still in the vendors' safe, nine people can retrieve tier 0 passwords, and three safes have not been reviewed this quarter.
- **Use:** nine checkouts with no ticket and three tier 0 sessions not recorded.
- **Workstations:** 22 engineers in Zaragoza and 16 developers in Madrid are local administrators (eight of them already have elevation rules), and 27 devices in Lisbon have no LAPS.

The result: **RED**; 57 of 101 accounts (56.4 %) with nothing to fix, 4.9 points up on the last review; 16 accounts
outside the vault, 9 rotations failing, 7 red and 16 amber findings and 6 decisions.

## Use it with your own data

1. Export (read-only):
   ```bash
   export PVWA_URL=https://pvwa.example.com PVWA_TOKEN=...
   python scripts/export_cyberark.py --out data/
   ```
   and run `scripts/Get-PrivilegedAD.ps1` and, on the workstations, `scripts/Get-LocalAdmins.ps1`.
2. Map the platforms to the account types, add the tiers, the owners and the last logons to `data/accounts.csv`, the
   safes' last review dates, the members' status, the checkouts from the vault's activity report and
   `data/settings.json` with your limits. Then build the outputs:
   ```bash
   python -m pamreview review data/
   ```

The scripts only read, but they have not been run against every version: compare a few rows with the vault and the
directory before relying on them. [docs/vault-review-runbook.md](docs/vault-review-runbook.md) has the monthly cycle and
what to do with each finding.

The exports describe your most sensitive accounts: names, systems, who can open what. Keep them inside your organisation:

- real files at the top level (`accounts*.csv`, `checkouts*.csv`, `safes*.csv`, `members*.csv`, `endpoints*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed;
- the exports hold no passwords, and the vault token is read from the environment and never written to disk.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

13 tests: account type, rotation, member status, list and date parsing; a clean vault with no findings; accounts outside the vault, with no owner and dormant; failing and switched-off rotations; a logon with no checkout; checkouts with no ticket or recording; the safes; break-glass tests; the workstations; the score, the result and the decisions; other column names; the demo end to end; and a deterministic demo.

## Next steps

- Run it every month, and keep the score as `previous_score`.
- Send each safe owner their member list once a quarter.
- Add the vault to the leaver checklist, so nobody stays in a safe after leaving.
- Follow the admin roles of the cloud with [69-pim-role-activation-review](https://github.com/inigogonzalezgarcia/69-pim-role-activation-review).

## Background

Built from my work with privileged access:

- CyberArk and ManageEngine Password Manager Pro;
- Microsoft Intune Endpoint Privilege Management;
- Global Admin of Microsoft 365, PIM and just-in-time access in Entra ID, and Active Directory;
- audits against ISO 27001 and NIS2.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- your own tiers, safes, limits and owners;
- the export from ManageEngine Password Manager Pro or another vault;
- the checkouts straight from your SIEM;
- the pack in your team's wiki or ticketing tool.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT
