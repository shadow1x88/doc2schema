# Regenerate a fresh OpenCode phone pairing link, copy it to the clipboard, and
# push it to Telegram so it can be opened on the phone.
#
#   .\scripts\pair_phone.ps1
#
# Links are single-use and expire 5 minutes after they are printed, so run this
# right before you open the link on the phone.
param(
  [switch]$NoTelegram,
  [string]$TelegramTarget = "telegram:6083441596"
)

$ErrorActionPreference = "Stop"

# LAN IP (skip VPN adapters) — works when the phone is on the same wifi
$lan = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^127\.|^169\.254' -and
                       $_.InterfaceAlias -notmatch 'Loopback|vEthernet|WSL|VMware|VirtualBox|Tailscale|Surfshark|WireGuard' } |
        Select-Object -First 1).IPAddress

$out = opencode pair 2>&1 | Out-String
$urls = [regex]::Matches($out, 'https?://[^\s]+/auth/connect/[A-Za-z0-9]+') |
        ForEach-Object { $_.Value }
$remote = $urls | Where-Object { $_ -like 'https://*' } | Select-Object -First 1
$local  = $urls | Where-Object { $_ -like 'http://127*' } | Select-Object -First 1

if (-not $remote) { Write-Error "could not parse a pairing link from opencode output"; exit 1 }

$lanLink = $null
if ($lan) { $lanLink = "http://${lan}:28894" + ($remote -replace '^https://[^/]+', '') }

Write-Host ""
Write-Host "  REMOTE (anywhere):  $remote"
if ($lanLink) { Write-Host "  LAN    (same wifi): $lanLink" }
Write-Host "  expires in ~5 minutes, single use"
Write-Host ""

try { Set-Clipboard -Value $remote; Write-Host "  clipboard: copied remote link" } catch { }

$outDir = Join-Path $PSScriptRoot "..\out"
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
Set-Content -Path (Join-Path $outDir "pair_remote.txt") -Value $remote -Encoding utf8
if ($lanLink) { Set-Content -Path (Join-Path $outDir "pair_lan.txt") -Value $lanLink -Encoding utf8 }

if (-not $NoTelegram) {
  $msg = "OpenCode phone pairing link (one-time, ~5 min expiry):`n`n$remote"
  if ($lanLink) { $msg += "`n`nSame-wifi alternative:`n$lanLink" }
  $msg += "`n`nRegenerate anytime on the PC: scripts\pair_phone.ps1"
  try {
    $payload = @{ target = $TelegramTarget; message = $msg } | ConvertTo-Json -Compress
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:19988/mcp" -Method Post `
      -ContentType "application/json" -Body $payload -TimeoutSec 20
    Write-Host "  telegram: sent"
  } catch {
    Write-Host "  telegram: skipped ($($_.Exception.Message))"
  }
}
