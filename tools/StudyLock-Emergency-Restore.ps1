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
} catch { Add-Issue ("Could not stop StudyLock: " + $_.Exception.Message) }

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

$dnsBackup = Join-Path $stateDir "dns_backup.json"
if (Test-Path -LiteralPath $dnsBackup) {
    try {
        $d = Get-Content -LiteralPath $dnsBackup -Raw | ConvertFrom-Json
        if (($d.version -ne 2) -or ($d.interfaces -isnot [System.Array]) -or ($null -eq $d.adapters)) {
            throw "DNS backup is not a complete version 2 snapshot; it was left untouched."
        }
        $restoreItems = @()
        foreach ($nameValue in $d.interfaces) {
            $name = [string]$nameValue
            if ([string]::IsNullOrWhiteSpace($name)) { throw "DNS backup contains an empty adapter name." }
            $prop = $d.adapters.PSObject.Properties[$name]
            if ($null -eq $prop) { throw "DNS backup is missing adapter '$name'." }
            $entry = $prop.Value
            if ($entry.mode -eq "dhcp") {
                $restoreItems += [pscustomobject]@{ Name = $name; Mode = "dhcp"; Servers = @() }
            } elseif (($entry.mode -eq "static") -and ($entry.servers -is [System.Array]) -and ($entry.servers.Count -gt 0)) {
                $servers = @($entry.servers | ForEach-Object { [string]$_ })
                if ($servers | Where-Object { [string]::IsNullOrWhiteSpace($_) }) {
                    throw "DNS backup contains an empty static DNS address for '$name'."
                }
                $restoreItems += [pscustomobject]@{ Name = $name; Mode = "static"; Servers = $servers }
            } else {
                throw "DNS mode or static server list is unknown for '$name'; backup was left untouched."
            }
        }
        if ($restoreItems.Count -eq 0) { throw "DNS backup contains no adapters." }
        foreach ($item in $restoreItems) {
            if ($item.Mode -eq "dhcp") {
                Set-DnsClientServerAddress -InterfaceAlias $item.Name -ResetServerAddresses -ErrorAction Stop
            } else {
                Set-DnsClientServerAddress -InterfaceAlias $item.Name -ServerAddresses $item.Servers -ErrorAction Stop
                $actual = @(Get-DnsClientServerAddress -InterfaceAlias $item.Name -AddressFamily IPv4 -ErrorAction Stop |
                    Select-Object -ExpandProperty ServerAddresses)
                if (($actual -join ",") -ne ($item.Servers -join ",")) {
                    throw "DNS verification failed for adapter '$($item.Name)'."
                }
            }
            Write-Status ("Restored DNS for adapter '{0}' to {1}." -f $item.Name, $item.Mode)
        }
        Remove-Item -LiteralPath $dnsBackup -Force
        Write-Status "All saved DNS settings were restored and verified; removed the consumed DNS backup."
    } catch { Add-Issue ("DNS restoration failed: " + $_.Exception.Message) }
} else {
    Write-Status "No DNS backup exists; DNS settings were not changed."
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

try { & ipconfig.exe /flushdns | Out-Null; Write-Status "Flushed the Windows DNS cache." } catch {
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
