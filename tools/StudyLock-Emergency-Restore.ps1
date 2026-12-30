#requires -Version 5.1
# StudyLock emergency recovery. Restores only settings recorded by StudyLock.
$ErrorActionPreference = "Stop"
$stateDir = Join-Path $env:LOCALAPPDATA "StudyLock"
$logPath = Join-Path $stateDir "emergency-restore.log"
$proxyKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings"
$hostsPath = Join-Path $env:windir "System32\drivers\etc\hosts"
$startupDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$issues = New-Object System.Collections.Generic.List[string]

function Write-Status {
    param([string]$Message)
    Write-Host $Message
    try { Add-Content -LiteralPath $logPath -Value ("[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message) -Encoding UTF8 } catch {}
}
function Add-Issue {
    param([string]$Message)
    $script:issues.Add($Message)
    Write-Status ("WARNING: " + $Message)
}

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "StudyLock recovery needs administrator permission. Approve the UAC prompt."
    $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $PSCommandPath + '"'
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $arguments
    exit 0
}

New-Item -ItemType Directory -Path $stateDir -Force | Out-Null
Write-Status "Starting StudyLock emergency recovery."

try {
    $app = Get-Process -Name "StudyLock" -ErrorAction SilentlyContinue
    if ($app) {
        $app | Stop-Process -Force -ErrorAction Stop
        Write-Status "Stopped the StudyLock desktop process."
    }
} catch {
    Add-Issue ("Could not stop StudyLock; no network changes made: " + $_.Exception.Message)
    Read-Host "Press Enter to close"
    exit 1
}

$proxyBackup = Join-Path $stateDir "proxy_backup.json"
try {
    if (Test-Path -LiteralPath $proxyBackup) {
        $p = Get-Content -LiteralPath $proxyBackup -Raw | ConvertFrom-Json
        if (($p.ProxyEnable -notin @(0, 1)) -or
            ($p.ProxyServer -isnot [string]) -or
            ($p.ProxyOverride -isnot [string])) {
            throw "Proxy backup is incomplete or invalid; it was left untouched."
        }
        if (-not (Test-Path $proxyKey)) { New-Item -Path $proxyKey -Force | Out-Null }
        New-ItemProperty -Path $proxyKey -Name "ProxyEnable" -PropertyType DWord -Value ([int]$p.ProxyEnable) -Force | Out-Null
        New-ItemProperty -Path $proxyKey -Name "ProxyServer" -PropertyType String -Value $p.ProxyServer -Force | Out-Null
        New-ItemProperty -Path $proxyKey -Name "ProxyOverride" -PropertyType String -Value $p.ProxyOverride -Force | Out-Null
        Remove-Item -LiteralPath $proxyBackup -Force
        Write-Status "Restored the saved Windows proxy settings; removed the consumed proxy backup."
    } else {
        $current = Get-ItemProperty -Path $proxyKey -ErrorAction Stop
        if (($current.ProxyEnable -eq 1) -and ($current.ProxyServer -eq "127.0.0.1:17890")) {
            Set-ItemProperty -Path $proxyKey -Name "ProxyEnable" -Value 0 -ErrorAction Stop
            Write-Status "Disabled the exact StudyLock local proxy; no original proxy backup was available."
        } else {
            Write-Status "No proxy backup or active StudyLock proxy found; left proxy settings unchanged."
        }
    }
} catch { Add-Issue ("Proxy restoration failed: " + $_.Exception.Message) }

# Use IPv4-specific netsh commands. Set-DnsClientServerAddress -ResetServerAddresses
# by alias alone can reset IPv6 as well. Validation checks configuration, not
# resolver reachability (recovery must work offline).
function Invoke-DnsNetsh {
    param([string[]]$Arguments)
    $output = & netsh.exe interface ipv4 @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ("netsh failed: " + ($output -join " ")) }
    return ($output -join "`n")
}
function Get-IPv4DnsState {
    param([string]$Name)
    $output = Invoke-DnsNetsh -Arguments @("show", "dnsservers", "name=$Name")
    if ($output -match '(?im)statically configured dns servers:[ \t]*([^\r\n]*)') {
        $first = $Matches[1].Trim()
        $rest = $output.Substring($output.IndexOf($Matches[0]) + $Matches[0].Length)
        $servers = @()
        if ($first -match '^\d+\.\d+\.\d+\.\d+$') { $servers += $first }
        foreach ($line in ($rest -split '\r?\n')) {
            $ip = $line.Trim()
            if (-not $ip) { continue }
            if ($ip -notmatch '^\d+\.\d+\.\d+\.\d+$') { break }
            $servers += $ip
        }
        if ($servers.Count -gt 0) { return [pscustomobject]@{ Mode = "static"; Servers = $servers } }
    } elseif ($output -match '(?i)configured through dhcp') {
        return [pscustomobject]@{ Mode = "dhcp"; Servers = @() }
    }
    throw "Cannot determine IPv4 DNS mode for '$Name'."
}
function Test-IPv4Address {
    param($Value)
    if ($Value -isnot [string]) { return $false }
    $ip = $null
    return ([System.Net.IPAddress]::TryParse($Value, [ref]$ip) -and
        $ip.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork -and
        $ip.ToString() -ceq $Value)
}
function Restore-IPv4Dns {
    param($Item)
    if ($Item.Mode -eq "dhcp") {
        Invoke-DnsNetsh -Arguments @("set", "dnsservers", "name=$($Item.Name)", "source=dhcp") | Out-Null
    } else {
        Invoke-DnsNetsh -Arguments @("set", "dnsservers", "name=$($Item.Name)", "source=static",
            "address=$($Item.Servers[0])", "validate=no") | Out-Null
        for ($i = 1; $i -lt $Item.Servers.Count; $i++) {
            Invoke-DnsNetsh -Arguments @("add", "dnsservers", "name=$($Item.Name)",
                "address=$($Item.Servers[$i])", "index=$($i + 1)", "validate=no") | Out-Null
        }
    }
    $actual = Get-IPv4DnsState -Name $Item.Name
    if (($actual.Mode -ne $Item.Mode) -or (($actual.Servers -join ",") -ne ($Item.Servers -join ","))) {
        throw "IPv4 DNS verification failed for adapter '$($Item.Name)'."
    }
}
function Get-DnsRestoreItems {
    param($Snapshot)
    if (($null -ne $Snapshot.version -and $Snapshot.version -ne 2) -or ($Snapshot.interfaces -isnot [System.Array]) -or
        ($null -eq $Snapshot.adapters) -or ($Snapshot.interfaces.Count -eq 0)) {
        throw "DNS backup is not a complete version 2 snapshot; it was left untouched."
    }
    $seen = @{}
    foreach ($name in $Snapshot.interfaces) {
        if (($name -isnot [string]) -or [string]::IsNullOrWhiteSpace($name) -or $seen.ContainsKey($name)) {
            throw "DNS backup contains an invalid or duplicate adapter name."
        }
        $seen[$name] = $true
        $prop = $Snapshot.adapters.PSObject.Properties[$name]
        if ($null -eq $prop) { throw "DNS backup is missing adapter '$name'." }
        $entry = $prop.Value
        if (($Snapshot.version -eq 2) -and ($entry.mode -eq "dhcp") -and ($entry.servers -is [System.Array]) -and ($entry.servers.Count -eq 0)) {
            [pscustomobject]@{ Name = $name; Mode = "dhcp"; Servers = @() }
        } elseif (($entry.mode -eq "static") -and ($entry.servers -is [System.Array]) -and ($entry.servers.Count -gt 0)) {
            foreach ($ip in $entry.servers) {
                if (-not (Test-IPv4Address $ip)) { throw "Invalid IPv4 DNS address for '$name'." }
            }
            [pscustomobject]@{ Name = $name; Mode = "static"; Servers = @($entry.servers) }
        } else {
            throw "DNS mode or server list is unknown for '$name'; backup was left untouched."
        }
    }
}
function Test-StudyLockDnsPair {
    param([string[]]$Servers)
    $addresses = ($Servers | Sort-Object) -join ","
    return ($addresses -eq "185.228.168.168,185.228.169.168" -or
        $addresses -eq "185.228.168.10,185.228.169.11")
}

$dnsBackup = Join-Path $stateDir "dns_backup.json"
if (Test-Path -LiteralPath $dnsBackup) {
    try {
        $d = Get-Content -LiteralPath $dnsBackup -Raw | ConvertFrom-Json
        # Collect and validate every entry before editing any adapter.
        $restoreItems = @(Get-DnsRestoreItems -Snapshot $d)
        $failed = $false
        foreach ($item in $restoreItems) {
            try {
                Restore-IPv4Dns -Item $item
                Write-Status ("Restored and verified IPv4 DNS for '{0}' ({1})." -f $item.Name, $item.Mode)
            } catch {
                $failed = $true
                Add-Issue ("DNS restoration failed for '$($item.Name)': " + $_.Exception.Message)
            }
        }
        if (-not $failed) {
            & ipconfig.exe /flushdns | Out-Null
            if ($LASTEXITCODE -ne 0) { throw "Could not flush DNS cache; retaining DNS backup." }
            Remove-Item -LiteralPath $dnsBackup -Force
            Write-Status "All saved IPv4 DNS settings verified; removed the consumed backup."
        }
    } catch { Add-Issue ("DNS restoration failed: " + $_.Exception.Message) }
} else {
    Write-Status "No original DNS backup exists. Checking only for known StudyLock resolver pairs."
    try {
        foreach ($adapter in @(Get-DnsClientServerAddress -AddressFamily IPv4 -ErrorAction Stop)) {
            if (-not (Test-StudyLockDnsPair -Servers $adapter.ServerAddresses)) { continue }
            $name = $adapter.InterfaceAlias
            try {
                $current = Get-IPv4DnsState -Name $name
                if (($current.Mode -ne "static") -or (-not (Test-StudyLockDnsPair -Servers $current.Servers))) { continue }
                Write-Host "Adapter '$name' has static CleanBrowsing DNS: $($current.Servers -join ', ')."
                Write-Host "If this is left over from StudyLock and your DNS was automatic before, type RESET."
                Write-Host "If you intentionally used these servers or do not know your old settings, press Enter to keep them."
                if ((Read-Host "Reset IPv4 DNS on '$name' only?") -ceq "RESET") {
                    # Recheck immediately before changing the selected adapter.
                    $latest = Get-IPv4DnsState -Name $name
                    if (($latest.Mode -ne "static") -or (-not (Test-StudyLockDnsPair -Servers $latest.Servers))) {
                        throw "DNS changed during confirmation; no reset performed."
                    }
                    Write-Status "User authorized IPv4 DHCP recovery for '$name'; previous pair: $($latest.Servers -join ', ')."
                    Restore-IPv4Dns -Item ([pscustomobject]@{ Name = $name; Mode = "dhcp"; Servers = @() })
                    Write-Status "Verified automatic IPv4 DNS on '$name'; IPv6 was not changed."
                } else {
                    Write-Status "Kept DNS unchanged on '$name' as requested."
                }
            } catch { Add-Issue ("Could not recover DNS for '$name': " + $_.Exception.Message) }
        }
    } catch { Add-Issue ("Could not inspect DNS settings: " + $_.Exception.Message) }
}

try {
    if (Test-Path -LiteralPath $hostsPath) {
        $hostsText = [System.IO.File]::ReadAllText($hostsPath)
        $beginCount = [regex]::Matches($hostsText, "(?im)^\s*# BEGIN STUDYLOCK\s*$").Count
        $endCount = [regex]::Matches($hostsText, "(?im)^\s*# END STUDYLOCK\s*$").Count
        if (($beginCount -eq 0) -and ($endCount -eq 0)) {
            Write-Status "No StudyLock hosts block found; hosts file left unchanged."
        } elseif (($beginCount -eq 1) -and ($endCount -eq 1)) {
            $pattern = "(?ms)^\s*# BEGIN STUDYLOCK\s*\r?\n.*?^\s*# END STUDYLOCK\s*(?:\r?\n|$)"
            $updated = [regex]::Replace($hostsText, $pattern, "")
            if ($updated -eq $hostsText) { throw "Could not safely identify the marked hosts block." }
            $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
            Copy-Item -LiteralPath $hostsPath -Destination ($hostsPath + ".studylock-" + $stamp + ".bak") -ErrorAction Stop
            $utf8 = New-Object System.Text.UTF8Encoding($false)
            [System.IO.File]::WriteAllText($hostsPath, $updated, $utf8)
            Write-Status "Removed the marked StudyLock hosts block; saved a timestamped pre-change copy."
        } else {
            throw "Hosts markers are unbalanced or duplicated; hosts file was not modified."
        }
    } else {
        Add-Issue "Windows hosts file was not found."
    }
} catch { Add-Issue ("Hosts restoration failed: " + $_.Exception.Message) }

try {
    & schtasks.exe /Delete /TN "StudyLockResume" /F 2>$null | Out-Null
    foreach ($name in @("StudyLock_resume.bat", "StudyLock_resume.vbs")) {
        $path = Join-Path $startupDir $name
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force -ErrorAction Stop }
    }
    Write-Status "Removed StudyLock auto-resume task and startup launchers where present."
} catch { Add-Issue ("Could not fully remove auto-resume: " + $_.Exception.Message) }

try {
    Get-NetFirewallRule -DisplayName "StudyLock Phone Companion" -ErrorAction SilentlyContinue |
        Remove-NetFirewallRule -ErrorAction Stop
    Write-Status "Removed StudyLock companion firewall rules where present."
} catch { Add-Issue ("Could not remove StudyLock companion firewall rules: " + $_.Exception.Message) }

try { & ipconfig.exe /flushdns | Out-Null; if ($LASTEXITCODE -ne 0) { throw "ipconfig failed." }; Write-Status "Flushed the Windows DNS cache." } catch {
    Add-Issue ("Could not flush DNS cache: " + $_.Exception.Message)
}

if ($issues.Count -eq 0) {
    $sessionFile = Join-Path $stateDir "session.json"
    if (Test-Path -LiteralPath $sessionFile) {
        try {
            Remove-Item -LiteralPath $sessionFile -Force
            Write-Status "Cancelled the stale active session."
        } catch { Add-Issue ("Could not clear the stale session file: " + $_.Exception.Message) }
    }
}
if ($issues.Count -eq 0) {
    Write-Status "RECOVERY COMPLETED. Reopen your browser and test the internet."
    Write-Host "Recovery completed successfully." -ForegroundColor Green
} else {
    Write-Status ("RECOVERY INCOMPLETE. " + $issues.Count + " issue(s) need attention. Saved backups were retained when restoration failed.")
    Write-Host ("Recovery incomplete. See the log at: " + $logPath) -ForegroundColor Yellow
}
Write-Host ""
Read-Host "Press Enter to close"
if ($issues.Count -gt 0) { exit 1 }
