param(
  [switch]$Voice,
  [switch]$Ocr,
  [switch]$Shortcut
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "Nova PC setup" -ForegroundColor Cyan
Write-Host "Folder: $root"

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
  $py = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $py) {
  Write-Host "Python 3 was not found. Install it from https://python.org and rerun." -ForegroundColor Red
  exit 1
}
Write-Host "Python: $(& $py.Source --version)" -ForegroundColor Green

if ($Voice) {
  Write-Host "Installing voice extras (faster-whisper, sounddevice, openwakeword)..."
  & $py.Source -m pip install -r requirements-voice.txt
}
if ($Ocr) {
  Write-Host "Installing OCR extras (pillow, pytesseract)..."
  & $py.Source -m pip install -r requirements-ocr.txt
}

$ollama = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollama) {
  Write-Host "Ollama found. Local models:" -ForegroundColor Green
  ollama list
} else {
  Write-Host "Ollama not installed (optional)." -ForegroundColor Yellow
  Write-Host "  Download: https://ollama.com/download"
  Write-Host "  Then run: ollama pull qwen2.5:1.5b"
}

if ($Shortcut) {
  $desktop = [Environment]::GetFolderPath("Desktop")
  $target = Join-Path $root "scripts\Nova.vbs"
  $link = Join-Path $desktop "Nova PC.lnk"
  $shell = New-Object -ComObject WScript.Shell
  $sc = $shell.CreateShortcut($link)
  $sc.TargetPath = "wscript.exe"
  $sc.Arguments = "`"$target`""
  $sc.WorkingDirectory = $root
  $sc.Description = "Nova PC - local desktop assistant"
  $sc.Save()
  Write-Host "Desktop shortcut created: $link" -ForegroundColor Green
}

Write-Host ""
Write-Host "Done. Start with:  scripts\run.bat" -ForegroundColor Cyan
Write-Host "Or silent:         scripts\Nova.vbs"
