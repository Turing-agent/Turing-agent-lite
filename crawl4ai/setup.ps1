<#
.SYNOPSIS
    Starts self-hosted Crawl4AI (unlimited web scraping & screenshots) for Turing-Agent Lite.
#>
param([switch]$SkipStart)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$EnvExample = Join-Path $ScriptDir ".env.example"
$EnvFile = Join-Path $ScriptDir ".env"
$ComposeFile = Join-Path $ScriptDir "docker-compose.yml"

if (-not (Test-Path $EnvFile)) {
    $bytes = New-Object byte[] 24
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $token = ($bytes | ForEach-Object { $_.ToString("x2") }) -join ""
    $content = (Get-Content -Path $EnvExample -Raw) -replace "(?m)^CRAWL4AI_API_TOKEN=$", "CRAWL4AI_API_TOKEN=$token"
    Set-Content -Path $EnvFile -Value $content -Encoding UTF8 -NoNewline
    Write-Host "[Crawl4AI] Created $EnvFile with generated CRAWL4AI_API_TOKEN (gitignored)." -ForegroundColor Green
} else {
    Write-Host "[Crawl4AI] Existing .env found — keeping current token." -ForegroundColor Gray
}

if ($SkipStart) {
    Write-Host "[Crawl4AI] -SkipStart specified; skipping docker compose up." -ForegroundColor Yellow
    exit 0
}

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker daemon is not running. Start Docker Desktop and re-run .\setup.ps1."
    exit 1
}

docker compose -f $ComposeFile --env-file $EnvFile up -d
if ($LASTEXITCODE -ne 0) {
    Write-Error "docker compose up failed."
    exit 1
}

$PortLine = Select-String -Path $EnvFile -Pattern "^CRAWL4AI_PORT=(.+)$" | Select-Object -First 1
$Port = if ($PortLine) { $PortLine.Matches[0].Groups[1].Value.Trim() } else { "11235" }
Write-Host "[Crawl4AI] Started on http://localhost:$Port (health: /health)." -ForegroundColor Green
Write-Host "Set CRAWL4AI_BASE_URL and CRAWL4AI_API_TOKEN on your Turing-Agent Lite backend." -ForegroundColor Cyan
