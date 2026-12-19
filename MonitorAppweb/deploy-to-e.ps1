# deploy-to-e.ps1 - Copy a deployment-ready build of MonitorApp to E: drive
# Usage (PowerShell):
#   .\deploy-to-e.ps1                      -> copies to E:\MonitorAppweb
#   $env:DEST_PATH = "E:\custom"; .\deploy-to-e.ps1  -> copies to custom path
# Usage (Command Prompt / double-click):
#   deploy-to-e.bat                   -> copies to E:\MonitorAppweb
#   set DEST_PATH=E:\custom ^& deploy-to-e.bat  -> copies to custom path
# On the Linux server, run:
#   cp *.toml *.md *.jpg /opt/MonitorAppweb/
#   tar xzf ../monitorapp.tar.gz -C /opt/MonitorAppweb/

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Determine destination from environment variable or default.
# We use an env var because passing Windows paths through cmd.exe %*
# can corrupt backslash sequences before PowerShell sees them.
if ($env:DEST_PATH) {
    $dest = $env:DEST_PATH -replace '\\', '/'
} else {
    $dest = 'E:/MonitorAppweb'
}

$scriptDir  = $PSScriptRoot
$srcDir     = (Get-Item $scriptDir).FullName
$buildDir   = Join-Path $env:TEMP "monitorapp_deploy_tmp"

Write-Host "Building distribution..." -ForegroundColor Cyan
Write-Host ""

# Clean previous runs
if (Test-Path $buildDir) { Remove-Item -Recurse -Force $buildDir | Out-Null }
if (Test-Path $dest)     { Remove-Item -Recurse -Force $dest     | Out-Null }

# Create staging dirs
$stagingMonitorApp = Join-Path $buildDir "MonitorApp"
$stagingTemplates  = Join-Path $stagingMonitorApp "templates"
New-Item -ItemType Directory -Force $stagingTemplates | Out-Null
New-Item -ItemType Directory -Force $dest             | Out-Null

# Copy ALL package source files (*.py). NEVER revert to a hardcoded file list:
# the package has grown since this script was written - grouping.py (the
# compactor's grouping seam) and species.py were added AFTER the original
# whitelist, and a fixed list silently dropped them, producing a deploy that
# died at runtime with "ModuleNotFoundError: MonitorApp.grouping". Enumerating
# *.py picks up every current and future module automatically.
$pkgDir = Join-Path $srcDir "MonitorApp"
Get-ChildItem $pkgDir -Filter "*.py" -File | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $stagingMonitorApp $_.Name) -Force
    Write-Host ("  + MonitorApp/" + $_.Name)
}

# Copy templates
$tmplSrc = Join-Path (Join-Path $srcDir "MonitorApp") "templates"
if (Test-Path $tmplSrc) {
    Get-ChildItem ($tmplSrc + "\*.html") | ForEach-Object {
        Copy-Item $_.FullName $stagingTemplates -Force
        Write-Host ("  + templates/" + $_.Name)
    }
}

# Copy root-level assets and metadata
Write-Host ""
@("opossum.jpg","opossum32x32.jpg","pyproject.toml","README.md") | ForEach-Object {
    $src = Join-Path $srcDir $_
    if (Test-Path $src) {
        Copy-Item $src $buildDir -Force
    } else {
        Write-Host ("  ! Missing: " + $_ + " (optional)") -ForegroundColor DarkYellow
    }
}

# Move build to final destination
Copy-Item ($stagingMonitorApp + "\")    ($dest + "\") -Recurse -Force
Copy-Item ($buildDir + "\*")            ($dest + "\") -Force

# Cleanup temp
Remove-Item -Recurse -Force $buildDir | Out-Null

# Verify deployment - check app.py AND every module app.py / the compactor's
# seam hard-import (config, grouping, species). A missing one is a runtime
# ModuleNotFoundError, so fail the deploy loudly here instead of shipping a
# broken package.
$requiredModules = @("app.py","config.py","grouping.py","species.py")
$missing = @()
foreach ($m in $requiredModules) {
    if (-not (Test-Path (Join-Path $dest "MonitorApp/$m"))) { $missing += $m }
}
if ($missing.Count -gt 0) {
    Write-Host ""
    Write-Error ("[FAIL] Deploy failed - missing required module(s) in " + $dest + "/MonitorApp: " + ($missing -join ", "))
    exit 1
}

Write-Host ""
Write-Host ("[OK] Deployment ready at: " + $dest) -ForegroundColor Green
Get-ChildItem $dest -Name
Write-Host "--- MonitorApp/ ---"
Get-ChildItem (Join-Path $dest "MonitorApp") -Name
