#requires -Version 5.1
# Parse and exercise only the DNS helper functions with fake netsh. Never run
# the recovery program itself or alter a CI runner's network.
$ErrorActionPreference = "Stop"
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Join-Path $PSScriptRoot "StudyLock-Emergency-Restore.ps1"), [ref]$tokens, [ref]$errors)
if ($errors.Count -gt 0) { throw ($errors | Out-String) }
foreach ($function in $ast.FindAll({
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst]
}, $false)) {
    Invoke-Expression $function.Extent.Text
}
function Assert-True {
    param([bool]$Value, [string]$Message)
    if (-not $Value) { throw $Message }
}
Assert-True (Test-StudyLockDnsPair @("185.228.169.168", "185.228.168.168")) "Legacy pair not detected"
Assert-True (Test-StudyLockDnsPair @("185.228.168.10", "185.228.169.11")) "Adult pair not detected"
Assert-True (-not (Test-StudyLockDnsPair @("185.228.168.168", "8.8.8.8"))) "Unrelated DNS matched"
Assert-True (-not (Test-IPv4Address "2a0d:2a00::1")) "IPv6 accepted"
Assert-True (-not (Test-IPv4Address "999.1.1.1")) "Invalid IPv4 accepted"
Assert-True (Test-IPv4Address "10.0.0.53") "Valid static DNS rejected"

$script:commands = @()
$script:netshOutput = 'Statically Configured DNS Servers: 10.0.0.53' + "`n 10.0.0.54`n Register with which suffix: Primary only"
function Invoke-DnsNetsh {
    param([string[]]$Arguments)
    $script:commands += ($Arguments -join " ")
    if ($Arguments[0] -eq "show") { return $script:netshOutput }
}
$static = [pscustomobject]@{ Name = "Wi-Fi"; Mode = "static"; Servers = @("10.0.0.53", "10.0.0.54") }
Restore-IPv4Dns $static
Assert-True ($script:commands -contains "add dnsservers name=Wi-Fi address=10.0.0.54 index=2 validate=no") "Secondary DNS not restored offline"
$dhcp = [pscustomobject]@{ Name = "Wi-Fi"; Mode = "dhcp"; Servers = @() }
$script:netshOutput = "DNS servers configured through DHCP: 192.168.1.1"
Restore-IPv4Dns $dhcp
Assert-True ($script:commands -contains "set dnsservers name=Wi-Fi source=dhcp") "DHCP reset missing"
$script:netshOutput = "Statically Configured DNS Servers: 185.228.168.168"
$failed = $false
try { Restore-IPv4Dns $dhcp } catch { $failed = $true }
Assert-True $failed "Silent DHCP reset failure accepted"

$valid = '{"version":2,"interfaces":["Wi-Fi"],"adapters":{"Wi-Fi":{"mode":"dhcp","servers":[]}}}' | ConvertFrom-Json
Assert-True (@(Get-DnsRestoreItems $valid).Count -eq 1) "Valid journal rejected"
$invalid = '{"version":2,"interfaces":["Wi-Fi"],"adapters":{"Wi-Fi":{"mode":"static","servers":["::1"]}}}' | ConvertFrom-Json
$failed = $false
try { @(Get-DnsRestoreItems $invalid) | Out-Null } catch { $failed = $true }
Assert-True $failed "Invalid DNS snapshot accepted"
Write-Host "Emergency IPv4 DNS helper tests passed."
