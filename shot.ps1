Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public class WinShot {
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);
}
"@
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$asm = [Reflection.Assembly]::LoadFrom((Join-Path $root 'dist\GravityGunInstaller.exe'))
$t = $asm.GetType('GravityGunInstaller.MainForm')
$form = [Activator]::CreateInstance($t, $true)
$form.Show()
[Windows.Forms.Application]::DoEvents()
Start-Sleep -Milliseconds 500
[Windows.Forms.Application]::DoEvents()
$bmp = New-Object Drawing.Bitmap($form.Width, $form.Height)
$g = [Drawing.Graphics]::FromImage($bmp)
$hdc = $g.GetHdc()
[WinShot]::PrintWindow($form.Handle, $hdc, 0) | Out-Null
$g.ReleaseHdc($hdc)
$out = Join-Path $root '_test\gui.png'
$bmp.Save($out, [Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
$form.Close()
Write-Host "saved $out"
