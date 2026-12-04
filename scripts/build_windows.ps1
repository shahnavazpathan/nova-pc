# Build the portable exe and the Inno Setup installer for Nova PC.
#
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
#
# Requirements: Python 3.10+ (PyInstaller is installed automatically) and
# Inno Setup 6 (https://jrsoftware.org/isinfo.php) for the installer.

[CmdletBinding()]
param(
    [string]$Python = "python",
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root

function Find-SignTool {
    $cmd = Get-Command signtool.exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $roots = @(
        (Join-Path ${env:ProgramFiles(x86)} "Windows Kits\10\bin"),
        (Join-Path $env:ProgramFiles "Windows Kits\10\bin")
    )
    foreach ($root in $roots) {
        if (-not (Test-Path $root)) { continue }
        $found = Get-ChildItem $root -Recurse -Filter "signtool.exe" -ErrorAction SilentlyContinue |
            Where-Object { $_.FullName -match '\\x64\\signtool\.exe$' } |
            Sort-Object FullName -Descending |
            Select-Object -First 1
        if ($found) { return $found.FullName }
    }
    return $null
}

function Sign-NovaFile {
    param([string]$Path)
    if (-not $env:NOVAPC_SIGN_PFX) { return }
    if (-not (Test-Path $env:NOVAPC_SIGN_PFX)) {
        throw "NOVAPC_SIGN_PFX not found: $($env:NOVAPC_SIGN_PFX)"
    }
    $signTool = Find-SignTool
    if (-not $signTool) {
        throw "signtool.exe was not found. Install the Windows SDK, or unset NOVAPC_SIGN_PFX."
    }
    $timestamp = if ($env:NOVAPC_SIGN_TIMESTAMP) {
        $env:NOVAPC_SIGN_TIMESTAMP
    } else {
        "http://timestamp.digicert.com"
    }
    $signArgs = @(
        "sign", "/fd", "SHA256", "/td", "SHA256", "/tr", $timestamp,
        "/f", $env:NOVAPC_SIGN_PFX
    )
    if ($env:NOVAPC_SIGN_PASSWORD) { $signArgs += @("/p", $env:NOVAPC_SIGN_PASSWORD) }
    $signArgs += $Path

    Write-Host "Signing $(Split-Path -Leaf $Path)..." -ForegroundColor Cyan
    & $signTool @signArgs
    if ($LASTEXITCODE -ne 0) { throw "signtool sign failed for $Path" }
    & $signTool verify /pa $Path
    if ($LASTEXITCODE -ne 0) { throw "signtool verify failed for $Path" }
}


try {
    $init = Get-Content "nova\__init__.py" -Raw
    if ($init -notmatch '__version__\s*=\s*"([^"]+)"') {
        throw "Could not read __version__ from nova\__init__.py"
    }
    $Version = $Matches[1]

    if ($env:GITHUB_REF_NAME -and $env:GITHUB_REF_NAME -ne "v$Version") {
        throw "Tag $env:GITHUB_REF_NAME does not match app version $Version"
    }

    Write-Host "Building Nova PC $Version" -ForegroundColor Cyan
    if (-not $env:NOVAPC_SIGN_PFX) {
        Write-Host "No signing certificate configured; binaries will be unsigned." -ForegroundColor Yellow
    }

    & $Python -c "import PyInstaller" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "PyInstaller not found; installing..." -ForegroundColor Yellow
        & $Python -m pip install --upgrade pyinstaller
        if ($LASTEXITCODE -ne 0) { throw "Could not install PyInstaller" }
    }

    & $Python "scripts\make_icon.py"
    if ($LASTEXITCODE -ne 0) { throw "Icon generation failed" }
    & $Python "scripts\make_version_info.py"
    if ($LASTEXITCODE -ne 0) { throw "Version info generation failed" }

    Remove-Item "dist\NovaPC.exe" -Force -ErrorAction SilentlyContinue
    Remove-Item "build\pyinstaller" -Recurse -Force -ErrorAction SilentlyContinue

    & $Python -m PyInstaller `
        --noconfirm --clean --onefile --windowed `
        --name NovaPC `
        --icon "assets\nova.ico" `
        --add-data "assets;assets" `
        --version-file "build\version_info.txt" `
        --exclude-module numpy `
        --exclude-module faster_whisper `
        --exclude-module sounddevice `
        --exclude-module openwakeword `
        --exclude-module onnxruntime `
        --distpath "dist" `
        --workpath "build\pyinstaller" `
        "run_nova.py"
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }

    $Exe = Join-Path $Root "dist\NovaPC.exe"
    if (-not (Test-Path $Exe)) { throw "dist\NovaPC.exe was not produced" }

    Sign-NovaFile $Exe
    $Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash.ToLower()
    "$Hash  NovaPC.exe" | Set-Content -Encoding ascii "dist\NovaPC.exe.sha256"
    $SizeMb = [math]::Round((Get-Item $Exe).Length / 1MB, 1)
    Write-Host "Built dist\NovaPC.exe ($SizeMb MB)" -ForegroundColor Green

    if ($SkipInstaller) {
        Write-Host "Skipping installer (-SkipInstaller)" -ForegroundColor Yellow
        return
    }

    $Iscc = $null
    $Candidates = @(
        $env:ISCC,
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    foreach ($Candidate in $Candidates) {
        if ($Candidate -and (Test-Path $Candidate)) { $Iscc = $Candidate; break }
    }
    if (-not $Iscc -and (Get-Command iscc -ErrorAction SilentlyContinue)) {
        $Iscc = (Get-Command iscc).Source
    }
    if (-not $Iscc -and (Get-Command choco -ErrorAction SilentlyContinue)) {
        Write-Host "Inno Setup not found; installing with Chocolatey..." -ForegroundColor Yellow
        choco install innosetup -y --no-progress
        $Iscc = Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"
    }
    if (-not $Iscc -or -not (Test-Path $Iscc)) {
        throw "Inno Setup 6 (ISCC.exe) was not found. Install it from https://jrsoftware.org/isinfo.php or rerun with -SkipInstaller."
    }

    & $Iscc "/DAppVersion=$Version" "installer\nova.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed" }

    $Setup = Join-Path $Root "dist\NovaPC-Setup-$Version.exe"
    if (-not (Test-Path $Setup)) { throw "Installer was not produced at $Setup" }
    Sign-NovaFile $Setup
    $SetupHash = (Get-FileHash $Setup -Algorithm SHA256).Hash.ToLower()
    "$SetupHash  NovaPC-Setup-$Version.exe" | Set-Content -Encoding ascii "dist\NovaPC-Setup-$Version.exe.sha256"
    $SetupMb = [math]::Round((Get-Item $Setup).Length / 1MB, 1)
    Write-Host "Built dist\NovaPC-Setup-$Version.exe ($SetupMb MB)" -ForegroundColor Green
}
finally {
    Pop-Location
}
