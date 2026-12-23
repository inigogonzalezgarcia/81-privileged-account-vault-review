<#
.SYNOPSIS
  Writes one CSV line for this workstation: the members of the local Administrators group and whether Windows LAPS
  manages it. Read-only: it changes nothing. Run it as an Intune remediation (detection script only) or by hand, and
  collect the lines into endpoints.csv.
#>
[CmdletBinding()]
param([string]$Site = '', [string]$Out)

$admins = (Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction SilentlyContinue | ForEach-Object { ($_.Name -split '\\')[-1] }) -join ';'
$laps = 'No'; $set = ''
try {
    $e = Get-WinEvent -LogName 'Microsoft-Windows-LAPS/Operational' -MaxEvents 200 -ErrorAction Stop |
         Where-Object { $_.Id -in 10018, 10020, 10029 } | Select-Object -First 1
    if ($e) { $laps = 'Yes'; $set = $e.TimeCreated.ToString('yyyy-MM-dd') }
} catch { }
$row = [pscustomobject]@{ Device = $env:COMPUTERNAME; Site = $Site; LocalAdmins = $admins; LAPS = $laps; LAPSRotated = $set; EPM = '' }
if ($Out) { $row | Export-Csv -Path (Join-Path $Out "$($env:COMPUTERNAME).csv") -NoTypeInformation -Encoding UTF8 }
else { $row | ConvertTo-Csv -NoTypeInformation | Select-Object -Skip 1 }
exit 0
