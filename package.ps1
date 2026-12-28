#Requires -Version 7.2
[CmdletBinding()]
param(
    [ValidatePattern('^[a-fA-F0-9]{40}$')]
    [string]$SigningThumbprint
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64') { throw 'Use Windows x64 PowerShell.' }
Set-Location -LiteralPath $PSScriptRoot
$version = (Select-String -Path Cargo.toml -Pattern '^version = "(\d+\.\d+\.\d+)"').Matches.Groups[1].Value
$build = Join-Path $PSScriptRoot "target\package-$([guid]::NewGuid().ToString('N'))"
$payload = Join-Path $build 'Starlit-Akis'
$dist = Join-Path $PSScriptRoot 'dist'
$cache = Join-Path $PSScriptRoot 'target\downloads'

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
# The thumbprint selects a certificate in the current user's Windows store.
# A hardware token or cloud KSP keeps the private key outside the build tree.
function Invoke-AkisSignature([string]$Path) {
    & $signTool sign /sha1 $SigningThumbprint /s My /fd SHA256 /tr 'http://timestamp.digicert.com' /td SHA256 /d 'Starlit Akış' $Path
    Assert-Success "sign $Path"
    & $signTool verify /pa /all /tw $Path
    Assert-Success "verify $Path"
    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid' -or !$signature.TimeStamperCertificate -or
        $signature.SignerCertificate.Thumbprint -ne $SigningThumbprint) {
        throw "Expected a valid, timestamped signature from the selected certificate: $Path"
    }
}

$signing = $PSBoundParameters.ContainsKey('SigningThumbprint')
if ($signing) {
    $certificate = Get-ChildItem -LiteralPath 'Cert:\CurrentUser\My' -CodeSigningCert |
        Where-Object { $_.Thumbprint -eq $SigningThumbprint }
    if (!$certificate -or !$certificate.HasPrivateKey -or $certificate.Subject -eq $certificate.Issuer -or
        $certificate.NotBefore -gt (Get-Date) -or $certificate.NotAfter -le (Get-Date)) {
        throw 'A valid code-signing certificate with an accessible private key is required in CurrentUser\My.'
    }
    $signTool = Get-ChildItem -Path "${env:ProgramFiles(x86)}\Windows Kits\10\bin\*\x64\signtool.exe" -ErrorAction SilentlyContinue |
        Sort-Object { [version]$_.Directory.Parent.Name } -Descending |
        Select-Object -First 1 -ExpandProperty FullName
    if (!$signTool -or (Get-AuthenticodeSignature -LiteralPath $signTool).Status -ne 'Valid') {
        throw 'Install the Windows SDK signing tools.'
    }
    $dist = Join-Path $dist 'signed'
}
New-Item -ItemType Directory -Path $cache,$payload -Force | Out-Null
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

# Compile the on-demand Settings guide with the Windows .NET Framework compiler.
$framework = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319'
$references = 'UIAutomationClient','UIAutomationTypes','WindowsBase' | ForEach-Object { "/r:$framework\WPF\$_.dll" }
$guide = Join-Path $build 'Akis.Defaults.exe'
$source = Join-Path $build 'Defaults.cs'
(Get-Content -LiteralPath 'src\Defaults.cs' -Raw).Replace('AKIS_VERSION',$version) | Set-Content -LiteralPath $source -Encoding utf8
& "$framework\csc.exe" /nologo /warnaserror /optimize+ /target:winexe /platform:x64 /codepage:65001 /utf8output @references /win32icon:Akis\akis.ico /resource:installer\video-types.txt,types "/out:$guide" $source
Assert-Success 'build Settings guide'
& "$framework\csc.exe" /nologo /warnaserror /optimize+ /target:exe /main:GuideTests /platform:x64 /codepage:65001 /utf8output @references /resource:installer\video-types.txt,types "/out:$build\GuideTests.exe" $source 'installer\GuideTests.cs'
Assert-Success 'build guide tests'
& "$build\GuideTests.exe"
Assert-Success 'guide tests'


# Never publish a live portable_config folder. Copy only authored files.
$manifest = [ordered]@{
    INSTALLFOLDER = [ordered]@{
        'Akis.exe' = 'target\release\akis.exe'
        'Akis.Defaults.exe' = $guide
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
# Keep the updater independent of the running player and embed the release file list.
$update = Join-Path $build 'Akis.Update.exe'
$manifest.INSTALLFOLDER['Akis.Update.exe'] = $update
$updateFiles = foreach ($directory in $manifest.Keys) {
    foreach ($name in $manifest[$directory].Keys) {
        if ($directory -eq 'INSTALLFOLDER') { $name } else { Join-Path $folders[$directory] $name }
    }
}
$updateFiles | Sort-Object | Set-Content "$build\payload.txt" -Encoding ascii
$updateSource = Join-Path $build 'Updater.cs'
(Get-Content -LiteralPath 'src\Updater.cs' -Raw).Replace('AKIS_VERSION',$version) | Set-Content -LiteralPath $updateSource -Encoding utf8
# The portable manifest stays compatible with older updaters. The matching
# MCP runtime is included in the same verified MSI and portable ZIP as the player.
$runtime = Join-Path $build 'mcp-runtime'
$modules = 'server.py','audio_worker.py','video_worker.py','speakers.py','captions.py','backend.py','separate.py','motion.py'
New-Item -ItemType Directory -Path $runtime | Out-Null
foreach ($file in $modules) { Copy-Item -LiteralPath "mcp\$file" -Destination $runtime }
[System.IO.Compression.ZipFile]::CreateFromDirectory($runtime,"$build\mcp.zip",[System.IO.Compression.CompressionLevel]::Optimal,$false)
$updateArgs = @('/nologo','/warnaserror','/optimize+','/platform:x64','/codepage:65001','/utf8output',
    '/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Web.Extensions.dll',
    "/resource:$build\payload.txt,files","/resource:$build\mcp.zip,mcp.zip",$updateSource,'src\Release.cs','src\Install.cs')
foreach ($name in 'mpv.conf','input.conf','menu.conf') {
    $updateArgs += "/resource:Akis\portable_config\$name,$name"
}
& "$framework\csc.exe" /target:winexe /win32icon:Akis\akis.ico "/out:$update" @updateArgs
Assert-Success 'build updater'
& "$framework\csc.exe" /target:exe /main:UpdateTests "/out:$build\UpdateTests.exe" @updateArgs 'installer\UpdateTests.cs'
Assert-Success 'compile update tests'
& "$build\UpdateTests.exe"
Assert-Success 'update tests'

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
        if ($filename -in 'Akis.Defaults.exe','Akis.Update.exe' -and $signing) { Invoke-AkisSignature $file }
        if ($filename -eq 'Akis.exe') {
            $info = (Get-Item -LiteralPath $file).VersionInfo
            if ($info.ProductName -cne 'Starlit Akış' -or $info.ProductVersion -ne $version) {
                throw "Launcher metadata must match Starlit Akış $version"
            }
            if ($signing) { Invoke-AkisSignature $file }
        }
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
# Use the same per-user registry values as the portable launcher's opt-in action.
# MSI tracks individual values so removing it does not delete shared extension keys.
$extensions = (Get-Content -Raw -LiteralPath 'installer\video-types.txt').Trim() -split '\s+'
$registration = foreach ($line in Get-Content -LiteralPath 'installer\associations.txt') {
    $types = if ($line.Contains('{ext}')) { $extensions } else { @('') }
    foreach ($type in $types) {
        $key, $name, $value = $line.Replace('{ext}', $type).Split('|')
        $attr = if ($name) { ' Name="' + [Security.SecurityElement]::Escape($name) + '"' } else { '' }
        $data = if ($value) { $value.Replace('{exe}', '[INSTALLFOLDER]Akis.exe') } else { '[AkisEmpty]' }
        '          <RegistryValue Root="HKCU" Key="{0}"{1} Type="string" Value="{2}"/>' -f
            [Security.SecurityElement]::Escape($key), $attr, [Security.SecurityElement]::Escape($data)
    }
}
@"
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
  <Fragment>
    <ComponentGroup Id="Payload">
        <Component Id="WindowsAssociations" Guid="896BCBC2-8688-41BB-805E-6D5E905A27FD" Directory="INSTALLFOLDER" Win64="yes">
          <RegistryValue Root="HKCU" Key="Software\Starlit\Akis" Name="Associations" Type="integer" Value="1" KeyPath="yes"/>
$($registration -join [Environment]::NewLine)
        </Component>
        $($parts -join [Environment]::NewLine)
    </ComponentGroup>
  </Fragment>
</Wix>
"@ | Set-Content -LiteralPath "$build\Files.wxs" -Encoding utf8
$text = (Get-Content LICENSE -Raw).Replace('\','\\').Replace('{','\{').Replace('}','\}')
$rtf = '{\rtf1\ansi\deff0{\fonttbl{\f0 Segoe UI;}}\f0\fs18 ' + ($text -replace '\r?\n', '\par ') + '}'
Set-Content -LiteralPath "$build\license.rtf" -Value $rtf -Encoding ascii
$msi = Join-Path $build 'Starlit-Akis-Setup-x64.msi'
$zip = Join-Path $build 'Starlit-Akis-Portable-x64.zip'
& "$build\wix\candle.exe" -nologo -arch x64 "-dVersion=$version" "-dLicenseRtf=$build\license.rtf" -out "$build\" installer\Player.wxs "$build\Files.wxs"
Assert-Success 'candle'
# ICE91 concerns per-machine installs. This package only installs for the current user.
& "$build\wix\light.exe" -nologo -sice:ICE91 -ext WixUIExtension -cultures:tr-tr -out $msi -spdb "$build\Player.wixobj" "$build\Files.wixobj"
Assert-Success 'light'
if ($signing) { Invoke-AkisSignature $msi }
[System.IO.Compression.ZipFile]::CreateFromDirectory($payload,$zip,[System.IO.Compression.CompressionLevel]::Optimal,$true)
# Keep the MCP add-on separate so 0.4.x updaters still accept the exact player manifest.
$addon = Join-Path $build 'Starlit-Akis-MCP'
$addonZip = "$addon.zip"
New-Item -ItemType Directory -Path $addon | Out-Null
foreach ($file in ($modules + @('akis_mcp.py','codex_link.py','test_analysis.py','setup_audio.py','test_mcp.py','README.md','Codex-Bagla.cmd','Ses-Kur.cmd','GPU-Kur.cmd','Turbo-Kur.cmd'))) {
    Copy-Item -LiteralPath "mcp\$file" -Destination $addon
}
$skill = Join-Path $addon 'skills\akis-video'
New-Item -ItemType Directory -Path "$skill\agents" -Force | Out-Null
Copy-Item -LiteralPath 'mcp\skills\akis-video\SKILL.md','mcp\skills\akis-video\fresh.py' -Destination $skill
Copy-Item -LiteralPath 'mcp\skills\akis-video\agents\openai.yaml' -Destination "$skill\agents"
Copy-Item -LiteralPath 'LICENSE','THIRD-PARTY.md' -Destination $addon
[System.IO.Compression.ZipFile]::CreateFromDirectory($addon,$addonZip,[System.IO.Compression.CompressionLevel]::Optimal,$true)
$hashes = foreach ($artifact in $msi,$zip,$addonZip) {
    $hash = (Get-FileHash -LiteralPath $artifact -Algorithm SHA256).Hash.ToLowerInvariant()
    "$hash  $(Split-Path -Leaf $artifact)"
}
$hashes | Set-Content -LiteralPath "$build\SHA256SUMS.txt" -Encoding ascii
New-Item -ItemType Directory -Path $dist -Force | Out-Null
Copy-Item -LiteralPath $msi,$zip,$addonZip,"$build\SHA256SUMS.txt" -Destination $dist -Force
$hashes
