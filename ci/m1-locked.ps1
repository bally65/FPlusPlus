# Temporary local catalog. Never touch a user's package store.
[CmdletBinding()]
param([Parameter(Mandatory)][string]$HostDirectory,[switch]$Flang)
$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
$Cli = Join-Path $HostDirectory "offline.ps1"
$Source = Join-Path $PSScriptRoot "..\examples\local_packages"
$Registry = Join-Path $HostDirectory "registry"
$Project = Join-Path $HostDirectory "example"
$Executable = Join-Path $HostDirectory "checks\m1offline.exe"
$null = New-Item -ItemType Directory -Path $Registry
Copy-Item -LiteralPath (Join-Path $Source "app") -Destination $Project -Recurse
& $Cli -Action Pack -Project (Join-Path $Source "units") -Output (Join-Path $Registry "distances-1.0.1.fpk")
& $Cli -Action Pack -Project (Join-Path $Source "geometry") -Output (Join-Path $Registry "geometry-1.1.0.fpk")
& $Cli -Action Install -Project $Project -Registry $Registry
Rename-Item -LiteralPath $Registry -NewName "detached"
& $Cli -Action Verify -Project $Project
& $Cli -Action Build -Project $Project -Output $Executable -Flang:$Flang
$Answer = & $Executable
if ($LASTEXITCODE -ne 0 -or $Answer -notmatch "diagonal.*5\.0+E\+000") {
    throw "Wrong offline program result"
}
$Packets = @(Get-ChildItem -LiteralPath (Join-Path $Project ".fpp\store") -Force -File -Filter "*.fpk")
if ($Packets.Count -ne 2) { throw "Expected two packages" }
[IO.File]::AppendAllText($Packets[0].FullName,"X")
$Detected = $false
try { & $Cli -Action Verify -Project $Project } catch {
    if ($_.Exception.Message -ne "Package command failed") { throw }
    $Detected = $true
}
if (-not $Detected) { throw "Modified local packet accepted" }
Write-Output "PASS M1 pack, locked install, offline build and modified-packet rejection"
