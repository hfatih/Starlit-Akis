#Requires -Version 7.2
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64') { throw 'Use Windows x64 PowerShell.' }
Set-Location -LiteralPath $PSScriptRoot
$version = (Select-String -Path Cargo.toml -Pattern '^version = "(\d+\.\d+\.\d+)"').Matches.Groups[1].Value
$build = Join-Path $PSScriptRoot "target\package-$([guid]::NewGuid().ToString('N'))"
$payload = Join-Path $build 'Starlit-Akis'
$dist = Join-Path $PSScriptRoot 'dist'
$cache = Join-Path $PSScriptRoot 'target\downloads'
New-Item -ItemType Directory -Path $cache,$payload,$dist -Force | Out-Null

function Get-PinnedTool($name, $url, $sha256) {
    $path = Join-Path $cache "$name.zip"
    if (!(Test-Path -LiteralPath $path)) { Invoke-WebRequest -Uri $url -OutFile $path }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $sha256) {
        throw "SHA-256 mismatch: $name. Check the cached file $path."
    }
    Expand-Archive -LiteralPath $path -DestinationPath "$build\$name"
}
function Assert-Success($task) {
    if ($LASTEXITCODE -ne 0) { throw "$task failed ($LASTEXITCODE)" }
}
Get-PinnedTool 'mpv' 'https://github.com/mpv-player/mpv/releases/download/v0.42.0/mpv-v0.42.0-x86_64-w64-mingw32-full.zip' 'c7d4ff6a67dd33659f71d81efa56335fea2213c7522fd67235f3abf0d9ea1dbd'
Get-PinnedTool 'wix' 'https://github.com/wixtoolset/wix3/releases/download/wix3141rtm/wix314-binaries.zip' '6ac824e1642d6f7277d0ed7ea09411a508f6116ba6fae0aa5f2c7daa2ff43d31'
# Rust panic locations in dependencies can otherwise disclose the builder's home path.
$homePath = [Environment]::GetFolderPath('UserProfile')
$flags = @("--remap-path-prefix=$homePath=/build", "--remap-path-prefix=$PSScriptRoot=/src/akis")
$oldFlags = $env:CARGO_ENCODED_RUSTFLAGS
try {
    $env:CARGO_ENCODED_RUSTFLAGS = $flags -join [char]31
    cargo test --locked
    Assert-Success 'cargo test'
    cargo build --locked --release --target-dir "$PSScriptRoot\target"
    Assert-Success 'cargo build'
} finally {
    $env:CARGO_ENCODED_RUSTFLAGS = $oldFlags
}
$binary = [IO.File]::ReadAllBytes("$PSScriptRoot\target\release\akis.exe")
if ([Text.Encoding]::UTF8.GetString($binary).Contains($homePath,[StringComparison]::OrdinalIgnoreCase)) {
    throw 'Unexpected build path in launcher'
}

# Never publish a live portable_config folder. Copy only authored files.
$manifest = [ordered]@{
    INSTALLFOLDER = [ordered]@{
        'Akis.exe' = 'target\release\akis.exe'
        'akis.ico' = 'Akis\akis.ico'
        'Kullanim.txt' = 'Akis\Kullanim.txt'
        'LICENSE' = 'LICENSE'
        'THIRD-PARTY.md' = 'THIRD-PARTY.md'
        'mpv.exe' = "$build\mpv\mpv.exe"
        'mpv.com' = "$build\mpv\mpv.com"
        'LICENSE.GPL' = "$build\mpv\LICENSE.GPL"
    }
    Config = @{}
    Scripts = @{}
    Licenses = @{}
}
foreach ($f in 'input.conf','menu.conf','mpv.conf','pencere.lua','akis.bgra','cam.glsl') {
    $manifest.Config[$f] = "Akis\portable_config\$f"
}
foreach ($f in 'akis.lua','osc.lua') { $manifest.Scripts[$f] = "Akis\portable_config\scripts\$f" }
foreach ($f in 'rfd.txt','log.txt','raw-window-handle.txt','windows-rs.txt') { $manifest.Licenses[$f] = "licenses\$f" }
$folders = @{ INSTALLFOLDER=''; Config='portable_config'; Scripts='portable_config\scripts'; Licenses='licenses' }
$parts = foreach ($directory in $manifest.Keys) {
    $dir = Join-Path $payload $folders[$directory]
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $folderCleanup = '<RemoveFolder Id="Empty_{0}" On="uninstall"/>' -f $directory
    foreach ($filename in ($manifest[$directory].Keys | Sort-Object)) {
        $id = 'File_' + ($filename -replace '[^a-zA-Z0-9]', '_')
        # The per-user registry key path requires a stable component ID across upgrades.
        $key = [Text.Encoding]::UTF8.GetBytes("Starlit-Akis/$directory/$filename")
        $bytes = [Security.Cryptography.SHA256]::HashData($key)
        $guid = [guid]::new([byte[]]$bytes[0..15])
        $file = Join-Path $dir $filename
        Copy-Item -LiteralPath $manifest[$directory][$filename] -Destination $file
        $source = [System.Security.SecurityElement]::Escape($file)
        @"
        <Component Id="$id" Directory="$directory" Guid="$guid" Win64="yes">
          $folderCleanup
          <File Id="Data_$id" Name="$filename" Source="$source"/>
          <RegistryValue Root="HKCU" Key="Software\Starlit\Akis\Files" Name="$id" Type="integer" Value="1" KeyPath="yes"/>
        </Component>
"@
        $folderCleanup = ''
    }
}
@"
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
  <Fragment>
    <ComponentGroup Id="Payload">
        $($parts -join [Environment]::NewLine)
    </ComponentGroup>
  </Fragment>
</Wix>
"@ | Set-Content -LiteralPath "$build\Files.wxs" -Encoding utf8
$text = (Get-Content LICENSE -Raw).Replace('\','\\').Replace('{','\{').Replace('}','\}')
$rtf = '{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}}\f0\fs18 ' + ($text -replace '\r?\n', '\par ') + '}'
Set-Content -LiteralPath "$build\license.rtf" -Value $rtf -Encoding ascii
$msi = Join-Path $dist 'Starlit-Akis-Setup-x64.msi'
$zip = Join-Path $dist 'Starlit-Akis-Portable-x64.zip'
& "$build\wix\candle.exe" -nologo -arch x64 "-dVersion=$version" "-dLicenseRtf=$build\license.rtf" -out "$build\" installer\Player.wxs "$build\Files.wxs"
Assert-Success 'candle'
# ICE91 concerns per-machine installs. This package only installs for the current user.
& "$build\wix\light.exe" -nologo -sice:ICE91 -ext WixUIExtension -cultures:tr-tr -out $msi -spdb "$build\Player.wixobj" "$build\Files.wixobj"
Assert-Success 'light'
[System.IO.Compression.ZipFile]::CreateFromDirectory($payload,"$build\portable.zip",[System.IO.Compression.CompressionLevel]::Optimal,$true)
Copy-Item -LiteralPath "$build\portable.zip" -Destination $zip -Force
$hashes = foreach ($artifact in $msi,$zip) {
    $hash = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $(Split-Path -Leaf $artifact)"
}
$hashes | Set-Content -LiteralPath "$dist\SHA256SUMS.txt" -Encoding ascii
$hashes
