# Sign the exact manifest bytes after building. Keep the signing secret out of
# build tools, child processes, logs, the source tree and release artifacts.
param([string]$Dist = (Join-Path $PSScriptRoot '..\dist'), [switch]$VerifyOnly)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
$rsa = [Security.Cryptography.RSACryptoServiceProvider]::new(2048, [Security.Cryptography.CspParameters]::new(24))
$rsa.PersistKeyInCsp = $false
try {
    if ($VerifyOnly) {
        if (-not $env:UPDATE_PUBLIC_KEY) { throw 'Set the trusted UPDATE_PUBLIC_KEY for verification.' }
        $rsa.FromXmlString($env:UPDATE_PUBLIC_KEY)
        if (-not $rsa.PublicOnly) { throw 'Expected public key only.' }
    } else {
        if (-not $env:UPDATE_PRIVATE_KEY) { throw 'Configure UPDATE_PRIVATE_KEY before publishing.' }
        try { $rsa.FromXmlString($env:UPDATE_PRIVATE_KEY) }
        catch { throw 'Invalid UPDATE_PRIVATE_KEY.' }
        if ($rsa.PublicOnly) { throw 'Expected a private signing key.' }
    }
    if ($rsa.KeySize -lt 2048) { throw 'Expected an RSA key of at least 2048 bits.' }
    $public = $rsa.ToXmlString($false)
    $Dist = (Resolve-Path -LiteralPath $Dist).Path
    $raw = [IO.File]::ReadAllBytes((Join-Path $Dist 'update.json'))
    $manifest = [Text.Encoding]::UTF8.GetString($raw) | ConvertFrom-Json
    $version = $manifest.version
    if ($version -notmatch '^\d+\.\d+\.\d+$') { throw 'Invalid version.' }
    foreach ($kind in 'portable','slim') {
        $asset = $manifest.packages.$kind
        $stem = "wallhaven-gallery-$version"
        if ($kind -eq 'portable') { $stem += '-portable' }
        if ($asset.file -cne "$stem.zip") { throw 'Unexpected asset name.' }
        $zip = Get-Item -LiteralPath (Join-Path $Dist "$stem.zip")
        if ($zip.Length -ne $asset.size -or (Get-FileHash -LiteralPath $zip.FullName -Algorithm SHA256).Hash -ne $asset.sha256) {
            throw 'Manifest and package do not match.'
        }
        $archive = [IO.Compression.ZipFile]::OpenRead($zip.FullName)
        try {
            $entry = $archive.GetEntry("$stem/update-public.xml")
            if (-not $entry) { throw 'Build with UPDATE_PUBLIC_KEY before signing.' }
            $reader = [IO.StreamReader]::new($entry.Open())
            try {
                if ($reader.ReadToEnd() -cne $public) { throw 'Package public key does not match signing key.' }
            } finally { $reader.Dispose() }
        } finally { $archive.Dispose() }
    }
    $sigPath = Join-Path $Dist 'update.json.sig'
    if ($VerifyOnly) { $signature = [IO.File]::ReadAllBytes($sigPath) }
    else { $signature = $rsa.SignData($raw, 'SHA256') }
    if (-not $rsa.VerifyData($raw, 'SHA256', $signature)) { throw 'Signature verification failed.' }
    if (-not $VerifyOnly) { [IO.File]::WriteAllBytes($sigPath, $signature) }
} finally { $rsa.Dispose() }
