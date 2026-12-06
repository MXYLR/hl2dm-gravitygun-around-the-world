# Build the single-file installer: dist\GravityGunInstaller.exe
#
# Requires the .NET Framework 4.x csc.exe bundled with Windows and the payload
# files under payload\. Usage:
#     powershell -ExecutionPolicy Bypass -File build.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$payload = Join-Path $root 'payload'
$dist = Join-Path $root 'dist'
$src = Join-Path $root 'installer\GravityGunInstaller.cs'
$manifest = Join-Path $root 'installer\app.manifest'

foreach ($p in @($src, $manifest)) {
    if (-not (Test-Path -LiteralPath $p)) { throw "missing file: $p" }
}

$names = @(
    'hl2.episodic.dll',
    'hl2.hl2.dll',
    'hl2.episodic.client.dll',
    'hl2.hl2.client.dll',
    'rtbr.server.dll',
    'swelter.server.dll',
    'twhl.server.dll',
    'twhl.client.dll',
    'thermal.thermalvision.raw',
    'thermal.glow_color.vmt',
    'thermal.halo_add_to_screen.vmt'
)
$resources = @()
foreach ($n in $names) {
    $p = Join-Path $payload $n
    if (-not (Test-Path -LiteralPath $p)) { throw "missing payload: $p" }
    $resources += "/resource:$p,$n"
}

$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (-not (Test-Path -LiteralPath $csc)) {
    $csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework\v4.0.30319\csc.exe'
}
if (-not (Test-Path -LiteralPath $csc)) { throw 'csc.exe not found (.NET Framework 4.x required)' }

if (-not (Test-Path -LiteralPath $dist)) { New-Item -ItemType Directory -Path $dist | Out-Null }
$out = Join-Path $dist 'GravityGunInstaller.exe'

& $csc /nologo /target:winexe /platform:anycpu /optimize+ /codepage:65001 `
    /win32manifest:"$manifest" /out:"$out" `
    /r:System.dll /r:System.Core.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll `
    "$src" @resources

if ($LASTEXITCODE -ne 0) { throw "csc failed: $LASTEXITCODE" }

$fi = Get-Item -LiteralPath $out
Write-Host ("OK  {0}  {1:N0} bytes" -f $fi.FullName, $fi.Length)
