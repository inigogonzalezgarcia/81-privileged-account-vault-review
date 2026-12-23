<#
.SYNOPSIS
  Lists the members of the privileged groups of Active Directory with their last logon and password age, to find the
  accounts that are not in the vault and to fill LastLogon in accounts.csv. Read-only.

.EXAMPLE
  .\Get-PrivilegedAD.ps1 -Out .\ad-privileged.csv
#>
[CmdletBinding()]
param(
    [string[]]$Groups = @('Domain Admins', 'Enterprise Admins', 'Schema Admins', 'Administrators', 'Account Operators', 'Backup Operators',
                          'Server Operators'),
    [string]$Out = '.\ad-privileged.csv'
)
Import-Module ActiveDirectory
$domain = (Get-ADDomain).DNSRoot
$rows = foreach ($g in $Groups) {
    Get-ADGroupMember -Identity $g -Recursive -ErrorAction SilentlyContinue | Where-Object objectClass -eq 'user' | ForEach-Object {
        $u = Get-ADUser $_ -Properties LastLogonDate, PasswordLastSet, Enabled, Description, ServicePrincipalName
        [pscustomobject]@{
            Account     = $u.SamAccountName
            System      = $domain
            Type        = if ($u.ServicePrincipalName) { 'Tier 0 service' } elseif ($g -in 'Domain Admins', 'Enterprise Admins') { 'Domain admin' } else { 'Personal admin' }
            Tier        = 0
            Group       = $g
            LastLogon   = if ($u.LastLogonDate) { $u.LastLogonDate.ToString('yyyy-MM-dd HH:mm') } else { '' }
            LastRotated = if ($u.PasswordLastSet) { $u.PasswordLastSet.ToString('yyyy-MM-dd') } else { '' }
            Enabled     = if ($u.Enabled) { 'Yes' } else { 'No' }
            Purpose     = $u.Description
        }
    }
}
$rows | Sort-Object Account -Unique | Export-Csv -Path $Out -NoTypeInformation -Encoding UTF8
Write-Host "$(@($rows).Count) privileged memberships written to $Out"
