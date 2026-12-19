# Thin Windows filesystem adapter for the native Fortran resolver.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet("Pack","Install","Verify","Build")][string]$Action,
    [Parameter(Mandatory)][string]$Project,
    [string]$Registry,
    [string]$Output,
    [switch]$Flang
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$Tool = Join-Path $PSScriptRoot "fpp-package.exe"
$Driver = Join-Path $PSScriptRoot "fpp.exe"

function Get-FppRegularPath([string]$Name,[bool]$Directory) {
    $Item = Get-Item -LiteralPath $Name -Force
    if ($Item.PSProvider.Name -ne "FileSystem" -or $Item.PSIsContainer -ne $Directory) {
        throw "Expected a local file or directory"
    }
    $Current = $Item
    while ($null -ne $Current) {
        if ($Current.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point" }
        if ($Current -is [IO.DirectoryInfo]) { $Current = $Current.Parent } else { $Current = $Current.Directory }
    }
    if ($Item.FullName.StartsWith("\\")) { throw "Use a local offline directory" }
    return $Item.FullName
}
function Invoke-FppPackage([string[]]$Arguments) {
    & $Tool @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Package command failed" }
}
function Test-FppSourceTree([string]$Folder) {
    foreach ($File in Get-ChildItem -LiteralPath $Folder -File -Filter "*.fplus" -Force) {
        $null = Get-FppRegularPath $File.FullName $false
    }
}

$Root = Get-FppRegularPath $Project $true
$null = Get-FppRegularPath (Join-Path $Root "fpp.pkg") $false
if ($Action -in @("Pack","Build")) {
    if (-not $Output -or (Test-Path -LiteralPath $Output)) { throw "Choose a new output file" }
    $Output = [IO.Path]::GetFullPath($Output)
    $null = Get-FppRegularPath ([IO.Path]::GetDirectoryName($Output)) $true
    Test-FppSourceTree $Root
}
if ($Action -eq "Pack") {
    $null = Get-FppRegularPath (Join-Path $Root "LICENSE") $false
    Invoke-FppPackage @("pack",$Root,$Output)
    return
}
$Lock = Get-FppRegularPath (Join-Path $Root "fpp.lock") $false
$Local = Join-Path $Root ".fpp"
$Store = Join-Path $Local "store"
if ($Action -eq "Install") {
    $Catalog = Get-FppRegularPath $Registry $true
    foreach ($Packet in Get-ChildItem -LiteralPath $Catalog -Filter "*.fpk" -Force) {
        $null = Get-FppRegularPath $Packet.FullName $false
    }
    if (-not (Test-Path -LiteralPath $Local)) { $null = New-Item -ItemType Directory -Path $Local }
    $null = Get-FppRegularPath $Local $true
    if (Test-Path -LiteralPath $Store) { throw "Existing package store found. Verify it or use a fresh project." }
    $Stage = Join-Path $Local ([Guid]::NewGuid().ToString("N"))
    $null = New-Item -ItemType Directory -Path $Stage
    try {
        Invoke-FppPackage @("install",$Root,$Stage,$Catalog)
        $Copy = Join-Path $Stage "fpp.lock"
        if ((Get-FileHash -LiteralPath $Lock).Hash -ne (Get-FileHash -LiteralPath $Copy).Hash) {
            throw "Resolved graph differs from the lock"
        }
        Remove-Item -LiteralPath $Copy
        [IO.Directory]::Move($Stage,$Store)
    } finally {
        if (Test-Path -LiteralPath $Stage) { Remove-Item -LiteralPath $Stage -Recurse -Force }
    }
    return
}
$null = Get-FppRegularPath $Store $true
foreach ($Packet in Get-ChildItem -LiteralPath $Store -Filter "*.fpk" -Force) {
    $null = Get-FppRegularPath $Packet.FullName $false
}
$Stage = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString("N"))
$null = New-Item -ItemType Directory -Path $Stage
try {
    Invoke-FppPackage @("verify",$Root,$Stage)
    Invoke-FppPackage @("extract",$Root,$Stage)
    foreach ($Dep in Get-ChildItem -LiteralPath $Stage -File -Filter "*.fplus") {
        if ((Test-Path -LiteralPath (Join-Path $Root $Dep.Name)) -or
            (Test-Path -LiteralPath (Join-Path (Join-Path $PSScriptRoot "stdlib") $Dep.Name))) {
            throw "A dependency would shadow a project or standard module"
        }
    }
    if ($Action -eq "Verify") { return }
    $null = Get-FppRegularPath (Join-Path $Root "main.fplus") $false
    foreach ($File in Get-ChildItem -LiteralPath $Root -File -Filter "*.fplus" -Force) {
        [IO.File]::Copy($File.FullName,(Join-Path $Stage $File.Name),$false)
    }
    $Options = @("build",(Join-Path $Stage "main.fplus"),"--std=m1","--deny-unsafe","-o",$Output)
    if ($Flang) { $Options += "--flang" }
    & $Driver @Options
    if ($LASTEXITCODE -ne 0) { throw "Checked offline build failed" }
} finally {
    Remove-Item -LiteralPath $Stage -Recurse -Force
}
