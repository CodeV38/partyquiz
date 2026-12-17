param(
    [Parameter(Position = 0)]
    [ValidateSet("ip", "secret", "port", "write-env", "set-frontend")]
    [string]$Action = "ip",
    [Parameter(Position = 1)]
    [string]$Value = ""
)

$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $scriptDir
$envPath = Join-Path $root ".env"
$envExamplePath = Join-Path $root ".env.example"
$composePath = Join-Path $root "docker-compose.yml"

function Get-RandomSecret {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([System.BitConverter]::ToString($bytes) -replace "-", "").ToLowerInvariant()
}

function Read-EnvMap {
    param([string]$Path)
    $map = [ordered]@{}
    if (-not (Test-Path -LiteralPath $Path)) { return $map }
    foreach ($line in [System.IO.File]::ReadAllLines($Path, [System.Text.Encoding]::UTF8)) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$') {
            $map[$Matches[1]] = $Matches[2].Trim()
        }
    }
    return $map
}

function Write-Utf8NoBom {
    param([string]$Path, [string[]]$Lines)
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllLines($Path, $Lines, $enc)
}

function Get-LanIPv4 {
    # Исключаем loopback, link-local и виртуальные адаптеры (Hyper-V, WSL, VMware, VPN и т.п.).
    $excludePattern = 'virtual|vethernet|hyper-v|wsl|vmware|virtualbox|vbox|loopback|tap|tun|tailscale|zerotier|hamachi|bluetooth|docker|default switch|npcap|pseudo|isatap|teredo|wintun|wireguard|radmin|openvpn'
    $routes = @()
    try {
        $routes = Get-NetRoute -DestinationPrefix "0.0.0.0/0" -ErrorAction SilentlyContinue
    } catch { $routes = @() }
    $gatewayIndexes = @{}
    foreach ($route in $routes) {
        if ($route.InterfaceIndex -and $route.NextHop -and $route.NextHop -ne "0.0.0.0") {
            $gatewayIndexes[[int]$route.InterfaceIndex] = $true
        }
    }

    $addresses = @()
    try {
        $addresses = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop
    } catch { $addresses = @() }

    $candidates = @()
    foreach ($addr in $addresses) {
        $ip = [string]$addr.IPAddress
        if (-not $ip -or $ip -like "127.*" -or $ip -like "169.254.*") { continue }
        $alias = [string]$addr.InterfaceAlias
        $desc = ""
        $status = ""
        try {
            $iface = Get-NetAdapter -InterfaceIndex $addr.InterfaceIndex -ErrorAction Stop
            $desc = [string]$iface.InterfaceDescription
            $status = [string]$iface.Status
        } catch { }
        $haystack = ("$alias $desc").ToLowerInvariant()
        if ($haystack -match $excludePattern) { continue }
        if ($status -and $status -ne "Up") { continue }
        $isWifi = [bool]($haystack -match 'wi-?fi|wireless|wlan|беспровод')
        $hasGateway = $gatewayIndexes.ContainsKey([int]$addr.InterfaceIndex)
        $candidates += [pscustomobject]@{
            IP         = $ip
            IsWifi     = $isWifi
            HasGateway = $hasGateway
            Alias      = $alias
        }
    }

    if ($candidates.Count -eq 0) { return $null }
    # Приоритет: Wi-Fi с шлюзом -> Wi-Fi -> физический адаптер с шлюзом -> остальные.
    $sorted = $candidates | Sort-Object `
        @{ Expression = { $_.IsWifi }; Descending = $true }, `
        @{ Expression = { $_.HasGateway }; Descending = $true }
    return [string]$sorted[0].IP
}

function Invoke-WriteEnv {
    Write-Host ""
    Write-Host "  Мастер настройки PartyQuiz" -ForegroundColor Cyan
    Write-Host "  Файл .env не найден — создадим его из .env.example."
    Write-Host "  Необязательные поля можно пропустить, нажав Enter."
    Write-Host ""

    $botToken = Read-Host "  BOT_TOKEN от @BotFather (Enter — пропустить)"
    $botUsername = Read-Host "  BOT_USERNAME без @ (Enter — пропустить)"
    $llmKey = Read-Host "  LLM_API_KEY для AI-генератора (Enter — пропустить)"

    $cleanToken = ([string]$botToken -replace "`r|`n", "").Trim()
    $cleanUsername = (([string]$botUsername -replace "`r|`n", "").Trim() -replace "^@", "")
    $cleanLlmKey = ([string]$llmKey -replace "`r|`n", "").Trim()
    $botSecret = Get-RandomSecret

    $replacements = @{
        "BOT_TOKEN"      = $cleanToken
        "BOT_USERNAME"   = $cleanUsername
        "LLM_API_KEY"    = $cleanLlmKey
        "BOT_API_SECRET" = $botSecret
    }
    $order = @("BOT_TOKEN", "BOT_USERNAME", "LLM_API_KEY", "BOT_API_SECRET")

    $template = @()
    if (Test-Path -LiteralPath $envExamplePath) {
        $template = [System.IO.File]::ReadAllLines($envExamplePath, [System.Text.Encoding]::UTF8)
    }
    if ($template.Count -eq 0) {
        $template = @(
            "# Настройки PartyQuiz (создано мастером start.bat)",
            "DATABASE_URL=sqlite+aiosqlite:///../data/partyquiz.db",
            "FRONTEND_BASE_URL=http://localhost:5173",
            "ADMIN_TOKEN=",
            "BOT_API_SECRET=change_me_bot_api_secret",
            "BOT_TOKEN=",
            "BOT_USERNAME=",
            "BACKEND_BASE_URL=http://127.0.0.1:8000",
            "LLM_BASE_URL=https://api.deepseek.com",
            "LLM_API_KEY=",
            "LLM_MODEL=deepseek-flash",
            "LLM_THINKING=false",
            "MEDIA_DIR=data/media",
            "SEED_DIR=data",
            "HTTP_PORT=80"
        )
    }

    $seen = @{}
    $out = New-Object System.Collections.Generic.List[string]
    foreach ($line in $template) {
        $handled = $false
        if ($line -notmatch '^\s*#' -and $line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=') {
            $key = $Matches[1]
            if ($replacements.ContainsKey($key)) {
                $out.Add("$key=$($replacements[$key])")
                $seen[$key] = $true
                $handled = $true
            }
        }
        if (-not $handled) { $out.Add($line) }
    }
    foreach ($key in $order) {
        if (-not $seen.ContainsKey($key)) {
            $out.Add("$key=$($replacements[$key])")
        }
    }

    Write-Utf8NoBom -Path $envPath -Lines ($out.ToArray())
    Write-Host ""
    Write-Host "  Файл .env создан. BOT_API_SECRET сгенерирован автоматически." -ForegroundColor Green
    if (-not $cleanToken) {
        Write-Host "  Telegram-бот не настроен — личный раунд будет доступен через веб-анкету." -ForegroundColor DarkGray
    }
    if (-not $cleanLlmKey) {
        Write-Host "  LLM_API_KEY не задан — AI-генератор отключён, остальное работает без ИИ." -ForegroundColor DarkGray
    }
    Write-Host ""
}

switch ($Action) {
    "secret" {
        Write-Output (Get-RandomSecret)
    }
    "ip" {
        $ip = Get-LanIPv4
        if (-not $ip) { exit 1 }
        Write-Output $ip
    }
    "port" {
        $defaultPort = 80
        if (Test-Path -LiteralPath $composePath) {
            $compose = [System.IO.File]::ReadAllText($composePath, [System.Text.Encoding]::UTF8)
            if ($compose -match '\$\{HTTP_PORT:-(\d+)\}') {
                $defaultPort = [int]$Matches[1]
            }
        }
        $port = $defaultPort
        $envMap = Read-EnvMap -Path $envPath
        if ($envMap.Contains("HTTP_PORT") -and $envMap["HTTP_PORT"] -match '^\d+$') {
            $port = [int]$envMap["HTTP_PORT"]
        }
        Write-Output $port
    }
    "write-env" {
        Invoke-WriteEnv
    }
    "set-frontend" {
        $url = ([string]$Value).Trim()
        if (-not $url) { exit 1 }
        $lines = @()
        if (Test-Path -LiteralPath $envPath) {
            $lines = [System.IO.File]::ReadAllLines($envPath, [System.Text.Encoding]::UTF8)
        }
        $found = $false
        $out = New-Object System.Collections.Generic.List[string]
        foreach ($line in $lines) {
            if ($line -match '^\s*FRONTEND_BASE_URL\s*=') {
                if (-not $found) {
                    $out.Add("FRONTEND_BASE_URL=$url")
                    $found = $true
                }
            } else {
                $out.Add($line)
            }
        }
        if (-not $found) { $out.Add("FRONTEND_BASE_URL=$url") }
        Write-Utf8NoBom -Path $envPath -Lines ($out.ToArray())
        Write-Output $url
    }
}
