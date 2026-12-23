# Vault review runbook

1. **Monthly, the first week:** export from the vault, the directory and the workstations, run the review and send
   `vault-pack.md` to the PAM team, the identity team and the safe owners.
2. **The same day:** the red findings. A logon with no checkout and a leaver in a safe are handled as security events:
   rotate the passwords concerned first, then find out.
3. **In the review (30 minutes):** the decisions, one owner each; the onboarding list for the next change window.
4. **Quarterly:** each safe owner confirms the members of their safe; break-glass accounts are tested and rotated.
5. **After the review:** the score as `previous_score`.

## What to do with each finding

| Code | Usual cause | What to do |
|---|---|---|
| NOT-VAULTED | Accounts created for a project, appliances, new servers | Onboard with automatic rotation; rotate on the way in |
| ROTATION-FAILED | The vault cannot reach the systems (a firewall change), a password changed by hand, a locked account | Fix the path, reconcile, verify |
| ROTATION-OFF | "The application breaks when the password changes" | A managed identity or gMSA, or fetch the password from the vault at run time |
| DIRECT-LOGON | Someone kept the password | Rotate now; find who and how in the system's logs and the SIEM |
| CHECKOUT-NO-TICKET | Reason not mandatory | Make it mandatory on tier 0 and tier 1 platforms |
| NOT-RECORDED | Direct RDP or SSH | Only through the session manager; block direct connections |
| SAFE-LEAVER | Leaver process does not reach the vault | Remove now; rotate what they could retrieve; add the vault to the leaver checklist |
| SAFE-WIDE | Groups added for convenience | Retrieve for few; "use" through the session manager or dual control for the rest |
| LOCAL-ADMIN | Exceptions that became permanent | Remove the right; elevation rules for what is needed |
| NO-LAPS | Policy not assigned, devices offline | Assign the Windows LAPS policy; check the old ones |
