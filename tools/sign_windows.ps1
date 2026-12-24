param([Parameter(Mandatory)][string]$Target)
$ErrorActionPreference = "Stop"
if (!$env:WINDOWS_PFX_BASE64 -and !$env:WINDOWS_PFX_PASSWORD) {
    Write-Host "Windows signing credentials absent. This build is unsigned."
    exit 0
}
if (!$env:WINDOWS_PFX_BASE64 -or !$env:WINDOWS_PFX_PASSWORD) {
    throw "Windows signing requires both PFX and password."
}
$flags = [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::EphemeralKeySet
$cert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new(
    [Convert]::FromBase64String($env:WINDOWS_PFX_BASE64), $env:WINDOWS_PFX_PASSWORD, $flags)
try {
    if (!$cert.HasPrivateKey) { throw "No private signing key." }
    $result = Set-AuthenticodeSignature -FilePath $Target -Certificate $cert -HashAlgorithm SHA256 -TimestampServer "http://timestamp.digicert.com"
    if ($result.Status -ne "Valid" -or !(Get-AuthenticodeSignature $Target).TimeStamperCertificate) {
        throw "Windows signature or timestamp verification failed."
    }
} finally {
    $cert.Dispose()
}
