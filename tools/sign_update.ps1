# The two ZIPs are the only published assets. Carry the signature and its exact
# input bytes in a hidden release comment, independent of Markdown line endings.
param(
    [string]$Dist = (Join-Path $PSScriptRoot '..\dist'),
    [string]$BodyPath = (Join-Path $PSScriptRoot '..\build\release-body.md'),
    [string]$ReleaseTag = '',
    [switch]$VerifyOnly
)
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
    $version = [IO.File]::ReadAllText((Join-Path $PSScriptRoot 'version.txt')).Trim()
    if ($version -notmatch '^(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}$') { throw 'Invalid version.' }
    $target = if ($version -ceq '0.9.1') { 'wallhaven-gallery-0.9.0' } else { "wallhaven-gallery-$version" }
    if (-not $ReleaseTag) { $ReleaseTag = $target }
    if ($ReleaseTag -cne $target) { throw 'Unexpected release tag.' }
    $BodyPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BodyPath)
    $notesPath = Join-Path $PSScriptRoot "..\docs\release-notes\wallhaven-gallery-$version.md"
    $notes = [IO.File]::ReadAllText($notesPath).Replace("`r", '').Trim()
    $marker = '<!-- wallhaven-update-v1:'
    if (-not $notes -or $notes.Contains($marker)) { throw 'Invalid release notes.' }
    if ($VerifyOnly) {
        $body = [IO.File]::ReadAllText($BodyPath).Replace("`r", '').Trim()
        $prefix = $notes + "`n`n" + $marker
        if (-not $body.StartsWith($prefix, [StringComparison]::Ordinal) -or -not $body.EndsWith(' -->')) {
            throw 'Unexpected release body.'
        }
        $fields = $body.Substring($prefix.Length, $body.Length - $prefix.Length - 4).Split(':')
        if ($fields.Length -ne 2) { throw 'Invalid update record.' }
        $raw = [Convert]::FromBase64String($fields[0])
        $signature = [Convert]::FromBase64String($fields[1])
        if (-not $rsa.VerifyData($raw, 'SHA256', $signature)) { throw 'Signature verification failed.' }
        $manifest = [Text.Encoding]::UTF8.GetString($raw) | ConvertFrom-Json
        if ($manifest.version -cne $version -or $manifest.release_tag -cne $ReleaseTag -or
            $manifest.notes -cne $notes) { throw 'Release mismatch.' }
    }
    $packages = @{}
    foreach ($kind in 'portable','slim') {
        $stem = "wallhaven-gallery-$version"
        if ($kind -eq 'portable') { $stem += '-portable' }
        $zip = Get-Item -LiteralPath (Join-Path $Dist "$stem.zip")
        $hash = (Get-FileHash -LiteralPath $zip.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
        $packages[$kind] = @{ file = $zip.Name; size = $zip.Length; sha256 = $hash }
        if ($VerifyOnly) {
            $asset = $manifest.packages.$kind
            if ($asset.file -cne $zip.Name -or $zip.Length -ne $asset.size -or $hash -cne $asset.sha256) {
                throw 'Manifest and package do not match.'
            }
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
    if (-not $VerifyOnly) {
        $manifest = @{ version = $version; release_tag = $ReleaseTag; packages = $packages; notes = $notes }
        $raw = [Text.Encoding]::UTF8.GetBytes(($manifest | ConvertTo-Json -Compress -Depth 5))
        $signature = $rsa.SignData($raw, 'SHA256')
        if (-not $rsa.VerifyData($raw, 'SHA256', $signature)) { throw 'Signature verification failed.' }
        $body = $notes + "`n`n" + $marker + [Convert]::ToBase64String($raw) + ':' +
                [Convert]::ToBase64String($signature) + ' -->'
        if ($body.Length -gt 65000) { throw 'Shorten the release notes before signing.' }
        [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($BodyPath))
        [IO.File]::WriteAllText($BodyPath, $body, [Text.UTF8Encoding]::new($false))
    }
} finally { $rsa.Dispose() }
