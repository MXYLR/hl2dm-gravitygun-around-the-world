$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $root 'dist\GravityGunInstaller.exe'
$test = Join-Path $root '_test'
$payload = Join-Path $root 'payload'

function Fail($msg) { throw "TEST FAILED: $msg" }
function Check($cond, $msg) { if (-not $cond) { Fail $msg } }

$asm = [Reflection.Assembly]::LoadFrom($exe)
$formType = $asm.GetType('GravityGunInstaller.MainForm')
$gbType = $asm.GetType('GravityGunInstaller.GameBox')
$kindType = $asm.GetType('GravityGunInstaller.GameKind')
$form = [Activator]::CreateInstance($formType, $true)

$flags = [Reflection.BindingFlags]'Instance,NonPublic'
$gamesField = $formType.GetField('_games', $flags)
$games = $gamesField.GetValue($form)

$install = $formType.GetMethod('InstallGame', $flags)
$restore = $formType.GetMethod('RestoreGame', $flags)
$patchFs = $formType.GetMethod('PatchFsDll', $flags)
$patchFont = $formType.GetMethod('PatchFontDll', $flags)

function Get-Game($kindName) {
    foreach ($g in $games) { if ($g.Kind.ToString() -eq $kindName) { return $g } }
    Fail "no game box $kindName"
}

function Set-Game($kindName, $path, $saveGuard) {
    $g = Get-Game $kindName
    $g.PathBox.Text = $path
    $g.Gravity.Checked = $true
    $g.SaveGuard.Checked = $saveGuard
    $g.UseCycle.Checked = $true
    $g.FontFix.Checked = $false
    $g.Thermal.Checked = $false
    return $g
}

function Invoke-Private($method, $methodArgs) {
    try { $method.Invoke($form, $methodArgs) | Out-Null }
    catch {
        $e = $_.Exception
        while ($e.InnerException) { $e = $e.InnerException }
        Fail ($e.Message)
    }
}

$expected = @{
    HL2 = @('hl2_complete\bin\server.dll', 'episodic\bin\server.dll', 'hl2\bin\server.dll')
    RtB = @('bin\server.dll')
    Swelter = @('Swelter\bin\server.dll')
    TWHL = @('bin\server.dll', 'bin\client.dll')
}
$paths = @{
    HL2 = (Join-Path $test 'hl2')
    RtB = (Join-Path $test 'rtb')
    Swelter = (Join-Path $test 'swelter')
    TWHL = (Join-Path $test 'twhl')
}
$resNames = @{
    HL2 = @('hl2.episodic.dll','hl2.episodic.dll','hl2.hl2.dll')
    RtB = @('rtbr.server.dll')
    Swelter = @('swelter.server.dll')
    TWHL = @('twhl.server.dll','twhl.client.dll')
}

Write-Host '--- install ---'
foreach ($k in $expected.Keys) {
    $g = Set-Game $k $paths[$k] ($k -eq 'HL2')
    Invoke-Private $install @($g)
    for ($i = 0; $i -lt $expected[$k].Count; $i++) {
        $target = Join-Path $paths[$k] $expected[$k][$i]
        $src = Join-Path $payload $resNames[$k][$i]
        Check (Test-Path -LiteralPath $target) "missing $target"
        $a = (Get-Item -LiteralPath $target).Length
        $b = (Get-Item -LiteralPath $src).Length
        Check ($a -eq $b) "$target size $a != payload $b"
        Check (Test-Path -LiteralPath ($target + '.gg-orig')) "no backup for $target"
    }
    Write-Host "  $k OK"
}

Write-Host '--- autoexec content ---'
$hl2Cfg = Get-Content -LiteralPath (Join-Path $paths.HL2 'hl2_complete\cfg\autoexec.cfg') -Raw
Check ($hl2Cfg -match 'HL2DM Gravity Gun Around the World: usecycle \(begin\)') 'usecycle block missing'
Check ($hl2Cfg -match 'HL2DM Gravity Gun Around the World: save guard \(begin\)') 'save guard block missing'
Check ($hl2Cfg -match 'no_trigger_autosave 0') 'no_trigger_autosave setting missing'
Check ($hl2Cfg -notmatch 'TWHL save settings') 'legacy TWHL block not removed'
Check ($hl2Cfg -match 'bind "x" "y"') 'user line lost'
foreach ($k in @('RtB','Swelter','TWHL')) {
    $cfg = Join-Path (Join-Path $paths[$k] $(if ($k -eq 'Swelter') { 'Swelter\cfg' } else { 'cfg' })) 'autoexec.cfg'
    $t = Get-Content -LiteralPath $cfg -Raw
    Check ($t -match 'usecycle \(begin\)') "$k usecycle block missing"
    Check ($t -notmatch 'save guard \(begin\)') "$k save guard block should be absent"
    Check ($t -notmatch 'TWHL save settings') "$k legacy block not removed"
}
Check ((Get-Content -LiteralPath (Join-Path $paths.RtB 'cfg\autoexec.cfg') -Raw) -match 'sv_unlockedchapters 10') 'RtB user line lost'
Write-Host '  OK'

Write-Host '--- restore ---'
foreach ($k in $expected.Keys) {
    $g = Get-Game $k
    Invoke-Private $restore @($g)
    for ($i = 0; $i -lt $expected[$k].Count; $i++) {
        $target = Join-Path $paths[$k] $expected[$k][$i]
        $first = [IO.File]::ReadAllText($target)
        Check ($first -match '^OLD') "restore of $target failed: $first"
    }
    Write-Host "  $k OK"
}
$hl2Cfg = Get-Content -LiteralPath (Join-Path $paths.HL2 'hl2_complete\cfg\autoexec.cfg') -Raw
Check ($hl2Cfg -notmatch 'Around the World') 'blocks not removed on restore'
Check ($hl2Cfg -match 'bind "x" "y"') 'user line lost on restore'

Write-Host '--- FileSystem patch ---'
$candidates = @()
try {
    $sp = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($sp) {
        $sp = $sp.Replace('/', '\')
        $candidates += (Join-Path $sp 'steamapps\common\Source SDK Base 2013 Singleplayer\bin\FileSystem_Stdio.dll')
        $vdf = Join-Path $sp 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) {
            foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) {
                $lib = $m.Groups[1].Value.Replace('\\\\','\')
                $candidates += (Join-Path $lib 'steamapps\common\Source SDK Base 2013 Singleplayer\bin\FileSystem_Stdio.dll')
            }
        }
    }
} catch { }
foreach ($d in 'C','D','E','F','G') {
    $candidates += "${d}:\SteamLibrary\steamapps\common\Source SDK Base 2013 Singleplayer\bin\FileSystem_Stdio.dll"
    $candidates += "${d}:\Program Files (x86)\Steam\steamapps\common\Source SDK Base 2013 Singleplayer\bin\FileSystem_Stdio.dll"
}
$realFs = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $realFs) { Write-Host '  (real FileSystem_Stdio.dll not found; skipping)' }
else {
    $refPatch = Join-Path (Split-Path -Parent $root) 'twhl\dist\TWHL_GUI_Installer\patch_fs_unc.ps1'
    $fsDir = Join-Path $test 'fs'
    if (Test-Path -LiteralPath $fsDir) { Remove-Item -Recurse -Force $fsDir }
    New-Item -ItemType Directory -Force -Path $fsDir | Out-Null
    $fsDll = Join-Path $fsDir 'FileSystem_Stdio.dll'
    Copy-Item -LiteralPath $realFs -Destination $fsDll -Force
    # The machine's SDK Base may already be patched; revert the copy manually
    # (the reference script refuses to touch anything while hl2.exe is running).
    $pre = [IO.File]::ReadAllBytes($fsDll)
    if (($pre[0x4539..0x453E] | ForEach-Object { $_.ToString('x2') }) -join ' ' -eq 'e8 bf 89 07 00 90') {
        $orig = [byte[]](0xFF, 0x90, 0xC0, 0x01, 0x00, 0x00)
        [Array]::Copy($orig, 0, $pre, 0x4539, 6)
        for ($i = 0; $i -lt 43; $i++) { $pre[0x7CEFD + $i] = 0 }
        [IO.File]::WriteAllBytes($fsDll, $pre)
    }
    $pre = [IO.File]::ReadAllBytes($fsDll)
    $preCall = ($pre[0x4539..0x453E] | ForEach-Object { $_.ToString('x2') }) -join ' '
    Check ($preCall -eq 'ff 90 c0 01 00 00') "stock revert failed: $preCall"
    Invoke-Private $patchFs @([string]$fsDll)
    Check (Test-Path -LiteralPath ($fsDll + '.gg-orig')) 'FS backup missing'
    $b1 = [IO.File]::ReadAllBytes($fsDll)
    Check ($b1.Length -eq 679424) 'FS size changed'
    $call = ($b1[0x4539..0x453E] | ForEach-Object { $_.ToString('x2') }) -join ' '
    Check ($call -eq 'e8 bf 89 07 00 90') "FS call bytes wrong: $call"
    Invoke-Private $patchFs @([string]$fsDll)
    $b2 = [IO.File]::ReadAllBytes($fsDll)
    Check (([Security.Cryptography.MD5]::Create().ComputeHash($b1) -join ',') -eq ([Security.Cryptography.MD5]::Create().ComputeHash($b2) -join ',')) 'FS second apply not idempotent'
    # Compare against the PowerShell reference implementation.
    if (Get-Process hl2 -ErrorAction SilentlyContinue) {
        Write-Host '  (hl2.exe running; reference comparison skipped)'
    } else {
        $fsDir2 = Join-Path $test 'fs2'
        if (Test-Path -LiteralPath $fsDir2) { Remove-Item -Recurse -Force $fsDir2 }
        New-Item -ItemType Directory -Force -Path $fsDir2 | Out-Null
        $fsDll2 = Join-Path $fsDir2 'FileSystem_Stdio.dll'
        Copy-Item -LiteralPath $realFs -Destination $fsDll2 -Force
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $refPatch -Dll $fsDll2 -Action apply -NoBackup | Out-Null
        if ($LASTEXITCODE -ne 0) { Fail 'reference patch_fs_unc.ps1 failed' }
        $h1 = (Get-FileHash -LiteralPath $fsDll -Algorithm MD5).Hash
        $h2 = (Get-FileHash -LiteralPath $fsDll2 -Algorithm MD5).Hash
        Check ($h1 -eq $h2) "FS patch differs from reference: $h1 vs $h2"
        Write-Host "  reference match ($h1)"
    }
    Write-Host '  OK'
}

Write-Host '--- flashlight font patch ---'
$vfCandidates = @()
try {
    $sp = (Get-ItemProperty 'HKCU:\Software\Valve\Steam' -ErrorAction SilentlyContinue).SteamPath
    if ($sp) {
        $sp = $sp.Replace('/', '\')
        $vfCandidates += (Join-Path $sp 'steamapps\common\Source SDK Base 2013 Singleplayer\bin\vguimatsurface.dll')
        $vfCandidates += (Join-Path $sp 'steamapps\common\Half-Life 2\bin\vguimatsurface.dll')
        $vdf = Join-Path $sp 'steamapps\libraryfolders.vdf'
        if (Test-Path $vdf) {
            foreach ($m in [regex]::Matches((Get-Content $vdf -Raw), '"path"\s+"([^"]+)"')) {
                $lib = $m.Groups[1].Value.Replace('\\\\','\')
                $vfCandidates += (Join-Path $lib 'steamapps\common\Source SDK Base 2013 Singleplayer\bin\vguimatsurface.dll')
                $vfCandidates += (Join-Path $lib 'steamapps\common\Half-Life 2\bin\vguimatsurface.dll')
            }
        }
    }
} catch { }
foreach ($d in 'C','D','E','F','G') {
    $vfCandidates += "${d}:\SteamLibrary\steamapps\common\Source SDK Base 2013 Singleplayer\bin\vguimatsurface.dll"
    $vfCandidates += "${d}:\SteamLibrary\steamapps\common\Half-Life 2\bin\vguimatsurface.dll"
}
$realVf = $vfCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $realVf) { Write-Host '  (real vguimatsurface.dll not found; skipping)' }
else {
    $fontDir = Join-Path $test 'font'
    if (Test-Path -LiteralPath $fontDir) { Remove-Item -Recurse -Force $fontDir }
    New-Item -ItemType Directory -Force -Path $fontDir | Out-Null
    $vfDll = Join-Path $fontDir 'vguimatsurface.dll'
    Copy-Item -LiteralPath $realVf -Destination $vfDll -Force

    # 1:1 byte-to-char mapping so string offsets equal file offsets.
    $latin = [Text.Encoding]::GetEncoding(28591)
    $stock = [IO.File]::ReadAllBytes($vfDll)
    $text = $latin.GetString($stock)
    $posA = $text.IndexOf("GetGlyphOutlineA`0")
    $posW = $text.IndexOf("GetGlyphOutlineW`0")
    if ($posA -lt 0 -and $posW -ge 0) {
        # 机器上的副本可能已打过；先把导入名翻回 A 作为原版。
        $stock[$posW + 15] = [byte][char]'A'
        [IO.File]::WriteAllBytes($vfDll, $stock)
        $stock = [IO.File]::ReadAllBytes($vfDll)
        $text = $latin.GetString($stock)
        $posA = $text.IndexOf("GetGlyphOutlineA`0")
    }
    Check ($posA -ge 0) 'no GetGlyphOutlineA import in reference DLL'
    $stockFile = Join-Path $fontDir 'stock.dll'
    [IO.File]::WriteAllBytes($stockFile, $stock)

    Invoke-Private $patchFont @([string]$vfDll)
    Check (Test-Path -LiteralPath ($vfDll + '.gg-orig')) 'font backup missing'
    $b1 = [IO.File]::ReadAllBytes($vfDll)
    Check ($b1.Length -eq $stock.Length) 'font patch changed DLL size'
    $expect = [byte[]]$stock.Clone()
    $expect[$posA + 15] = [byte][char]'W'
    $expectFile = Join-Path $fontDir 'expected.dll'
    [IO.File]::WriteAllBytes($expectFile, $expect)
    Check ((Get-FileHash -LiteralPath $vfDll -Algorithm MD5).Hash -eq (Get-FileHash -LiteralPath $expectFile -Algorithm MD5).Hash) 'font patch changed unexpected bytes'
    Invoke-Private $patchFont @([string]$vfDll)
    $b2 = [IO.File]::ReadAllBytes($vfDll)
    Check (([Security.Cryptography.MD5]::Create().ComputeHash($b1) -join ',') -eq ([Security.Cryptography.MD5]::Create().ComputeHash($b2) -join ',')) 'font second apply not idempotent'

    # 只勾手电筒修复时，不应替换 server.dll，只改引擎 DLL。
    $hl2FontDir = Join-Path $paths.HL2 'bin'
    New-Item -ItemType Directory -Force -Path $hl2FontDir | Out-Null
    $hl2Vf = Join-Path $hl2FontDir 'vguimatsurface.dll'
    Copy-Item -LiteralPath $stockFile -Destination $hl2Vf -Force
    $g = Get-Game 'HL2'
    $g.PathBox.Text = $paths.HL2
    $g.Gravity.Checked = $false
    $g.SaveGuard.Checked = $false
    $g.UseCycle.Checked = $false
    $g.FontFix.Checked = $true
    Invoke-Private $install @($g)
    Check ((Get-FileHash -LiteralPath $hl2Vf -Algorithm MD5).Hash -eq (Get-FileHash -LiteralPath $expectFile -Algorithm MD5).Hash) 'install did not patch HL2 vguimatsurface.dll'
    Check (Test-Path -LiteralPath ($hl2Vf + '.gg-orig')) 'HL2 font backup missing'
    Check ((Get-FileHash -LiteralPath ($hl2Vf + '.gg-orig') -Algorithm MD5).Hash -eq (Get-FileHash -LiteralPath $stockFile -Algorithm MD5).Hash) 'HL2 font backup is not the stock DLL'
    Write-Host '  OK'
}

Write-Host '--- thermal vision (HL2 only) ---'
Check (-not (Get-Game 'RtB').Thermal.Enabled) 'thermal checkbox must be disabled for RtB'
Check (-not (Get-Game 'Swelter').Thermal.Enabled) 'thermal checkbox must be disabled for Swelter'
Check (-not (Get-Game 'TWHL').Thermal.Enabled) 'thermal checkbox must be disabled for TWHL'
Check ((Get-Game 'HL2').Thermal.Enabled) 'thermal checkbox must be enabled for HL2'

$thermalDirs = @('hl2_complete','episodic','hl2')
foreach ($d in $thermalDirs) {
    $bin = Join-Path (Join-Path $paths.HL2 $d) 'bin'
    New-Item -ItemType Directory -Force -Path $bin | Out-Null
    $cli = Join-Path $bin 'client.dll'
    if (Test-Path -LiteralPath ($cli + '.gg-orig')) { Remove-Item -LiteralPath ($cli + '.gg-orig') -Force }
    [IO.File]::WriteAllText($cli, "OLDCLIENT-$d")
}
$g = Get-Game 'HL2'
$g.PathBox.Text = $paths.HL2
$g.Gravity.Checked = $false
$g.SaveGuard.Checked = $false
$g.UseCycle.Checked = $false
$g.FontFix.Checked = $false
$g.Thermal.Checked = $true

# 热成像的 client 必须与同构建 server 成对，所以只勾热成像也要换 server.dll。
Invoke-Private $install @($g)

$sizes = @{
    lut  = (Get-Item -LiteralPath (Join-Path $payload 'thermal.thermalvision.raw')).Length
    glow = (Get-Item -LiteralPath (Join-Path $payload 'thermal.glow_color.vmt')).Length
    halo = (Get-Item -LiteralPath (Join-Path $payload 'thermal.halo_add_to_screen.vmt')).Length
}
foreach ($d in $thermalDirs) {
    $hl2Build = ($d -eq 'hl2')
    $srvRes = if ($hl2Build) { 'hl2.hl2.dll' } else { 'hl2.episodic.dll' }
    $cliRes = if ($hl2Build) { 'hl2.hl2.client.dll' } else { 'hl2.episodic.client.dll' }
    $bin = Join-Path (Join-Path $paths.HL2 $d) 'bin'
    $srv = Join-Path $bin 'server.dll'
    $cli = Join-Path $bin 'client.dll'
    Check ((Get-Item -LiteralPath $srv).Length -eq (Get-Item -LiteralPath (Join-Path $payload $srvRes)).Length) "$d server size mismatch"
    Check ((Get-Item -LiteralPath $cli).Length -eq (Get-Item -LiteralPath (Join-Path $payload $cliRes)).Length) "$d client size mismatch"
    Check (Test-Path -LiteralPath ($cli + '.gg-orig')) "$d client backup missing"
    Check ((Get-Content -LiteralPath ($cli + '.gg-orig') -Raw) -match '^OLDCLIENT') "$d client backup is not the stock DLL"
    $custom = Join-Path (Join-Path $paths.HL2 $d) 'custom\hl2dm_physgun'
    Check ((Get-Item -LiteralPath (Join-Path $custom 'scripts\colorcorrection\thermalvision.raw')).Length -eq $sizes.lut) "$d LUT missing"
    Check ((Get-Item -LiteralPath (Join-Path $custom 'materials\dev\glow_color.vmt')).Length -eq $sizes.glow) "$d glow vmt missing"
    Check ((Get-Item -LiteralPath (Join-Path $custom 'materials\dev\halo_add_to_screen.vmt')).Length -eq $sizes.halo) "$d halo vmt missing"
}

Invoke-Private $restore @($g)
foreach ($d in $thermalDirs) {
    $bin = Join-Path (Join-Path $paths.HL2 $d) 'bin'
    $srv = Join-Path $bin 'server.dll'
    $cli = Join-Path $bin 'client.dll'
    Check ((Get-Content -LiteralPath $cli -Raw) -match '^OLDCLIENT') "$d client restore failed"
    Check ((Get-Content -LiteralPath $srv -Raw) -match '^OLD') "$d server restore failed"
    $custom = Join-Path (Join-Path $paths.HL2 $d) 'custom\hl2dm_physgun'
    Check (-not (Test-Path -LiteralPath (Join-Path $custom 'scripts\colorcorrection\thermalvision.raw'))) "$d LUT not removed"
    Check (-not (Test-Path -LiteralPath (Join-Path $custom 'materials\dev\glow_color.vmt'))) "$d glow vmt not removed"
    Check (-not (Test-Path -LiteralPath (Join-Path $custom 'materials\dev\halo_add_to_screen.vmt'))) "$d halo vmt not removed"
}
Write-Host '  OK'

Write-Host 'ALL TESTS PASSED'
