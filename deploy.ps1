#!/usr/bin/env pwsh
# Streamlit Cloud Deployment Script
# Prasyarat: Git, GitHub account

param([switch]$Help)

if ($Help) {
    Write-Host @"
USAGE: .\deploy.ps1

PRASYARAT:
  1. Git terinstall (git --version)
  2. Punya akun GitHub (github.com)
  3. GitHub CLI terinstall (gh --version)  [opsional]

STEP BY STEP:
  1. Jalankan script ini, akan push ke GitHub repository baru
  2. Buka https://share.streamlit.io
  3. Login dengan akun GitHub
  4. Klik 'New app'
  5. Pilih repository, branch 'main'
  6. Main file path: 'gui/app.py'
  7. Klik 'Deploy!' — tunggu 2-3 menit
  8. Buka URL yang diberikan

LIVE DEMO URL akan berupa: https://<nama-repo>.streamlit.app
"@
    exit 0
}

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host ""
Write-Host "=== Streamlit Cloud Deployment ===" -ForegroundColor Cyan

# 1. Cek git
try { git --version | Out-Null } catch { throw "Git tidak terinstall. Install dari: https://git-scm.com/" }
Write-Host "[OK] Git terinstall" -ForegroundColor Green

# 2. Cek apakah sudah ada remote
$remotes = git remote -v 2>$null
if ($remotes -match "origin") {
    Write-Host "[OK] Git remote 'origin' sudah ada" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "Punya repository GitHub untuk project ini?" -ForegroundColor Yellow
    Write-Host "  1: Ya, sudah buat di github.com"
    Write-Host "  2: Tidak, buat baru sekarang (butuh GitHub CLI: 'winget install GitHub.cli')"
    $choice = Read-Host "Pilih (1/2)"
    
    if ($choice -eq "2") {
        try { gh --version | Out-Null } catch { throw "GitHub CLI tidak ditemukan. Install via: winget install GitHub.cli" }
        gh auth login
        gh repo create "vibration-meter" --public --push --source=. --remote=origin
        Write-Host "[OK] Repository dibuat di GitHub" -ForegroundColor Green
    } else {
        $repoUrl = Read-Host "Masukkan URL repository GitHub (contoh: https://github.com/username/vibration-meter.git)"
        git remote add origin $repoUrl
    }
}

# 3. Push ke GitHub
Write-Host ""
Write-Host "Mem-push kode ke GitHub..." -ForegroundColor Yellow
git add .
git status

Write-Host ""
$confirm = Read-Host "Commit & push semua file di atas? (y/n)"
if ($confirm -ne "y") { Write-Host "Dibatalkan."; exit 0 }

git commit -m "Initial commit: Vibration Meter v1.0"
git branch -M main
git push -u origin main 2>$null

if ($LASTEXITCODE -ne 0) {
    Write-Host "Git push gagal. Coba manual: git push -u origin main" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Kode berhasil di-push ke GitHub" -ForegroundColor Green

# 4. Instruksi Streamlit Cloud
Write-Host ""
Write-Host "======================================================"
Write-Host "             STREAMLIT CLOUD DEPLOYMENT                "
Write-Host "======================================================"
Write-Host ""
Write-Host "1. Buka: https://share.streamlit.io" -ForegroundColor Yellow
Write-Host "2. Login dengan akun GitHub Anda"
Write-Host "3. Klik tombol 'New app' (kanan atas)"
Write-Host "4. Isi form:"
Write-Host "   - Repository: pilih 'vibration-meter'" -ForegroundColor White
Write-Host "   - Branch: main"
Write-Host "   - Main file path: gui/app.py" -ForegroundColor Cyan
Write-Host "   - App URL: vibration-meter (otomatis)"
Write-Host "5. Klik 'Deploy!' — tunggu 2-3 menit"
Write-Host ""
Write-Host "=========== LIVE URL ===========" -ForegroundColor Green
Write-Host "  https://vibration-meter.streamlit.app" -ForegroundColor Green
Write-Host "=================================" -ForegroundColor Green
Write-Host ""

# 5. Opsi ngrok untuk testing instant
Write-Host ""
Write-Host "=== ALTERNATIF: ngrok === (demo instant tanpa deployment)" -ForegroundColor DarkGray
Write-Host "  1. Download ngrok dari: https://ngrok.com/download"
Write-Host "  2. jalankan 'streamlit run gui\app.py' di terminal baru"
Write-Host "  3. jalankan 'ngrok http 8501'"
Write-Host "  4. Share URL yang muncul (contoh: https://abc123.ngrok.io)"
