# 恒泰五金 · 一键启动并打印访问信息（Windows PowerShell 5.1 / PowerShell 7 通用）
# 用法：
#   .\up.ps1
#   若执行策略拦截：powershell -ExecutionPolicy Bypass -File .\up.ps1
# 说明：
#   1) 若缺少 .env，自动复制 .env.example 并生成 48 位随机 SECRET_KEY
#   2) 校验 DEBUG=false 时 SECRET_KEY 非默认且长度 >= 32，避免后端启动循环崩溃
#   3) 执行 docker compose up -d --build 并等待 nginx 就绪，超时则返回非零退出码

$ErrorActionPreference = 'Stop'

# 切换到脚本所在仓库根目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ScriptDir

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host '[up] 未找到 docker 命令，请先安装并启动 Docker Desktop。' -ForegroundColor Red
    exit 1
}

function New-RandomSecretKey {
    $bytes = New-Object byte[] 24
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

# 安全读取 .env 中指定键（同名键后者覆盖前者，兼容注释、空行、CRLF、引号与行尾注释）
function Get-DotEnvValue {
    param(
        [Parameter(Mandatory = $true)][string]$Key,
        [string]$DefaultValue = ''
    )
    $result = $DefaultValue
    $envFile = Join-Path $ScriptDir '.env'
    if (-not (Test-Path -LiteralPath $envFile)) {
        return $result
    }
    $lines = @(Get-Content -LiteralPath $envFile -Encoding UTF8 -ErrorAction Stop)
    $pattern = "^(?:export\s+)?$([regex]::Escape($Key))\s*=(.*)$"
    foreach ($raw in $lines) {
        $line = "$raw".TrimStart([char]0xFEFF).Trim()
        if ($line -eq '' -or $line.StartsWith('#')) {
            continue
        }
        if ($line -notmatch $pattern) {
            continue
        }
        $value = $Matches[1]
        $commentIdx = $value.IndexOf('#')
        if ($commentIdx -ge 0) {
            $value = $value.Substring(0, $commentIdx)
        }
        $value = $value.Trim().Trim('"').Trim("'")
        $result = $value
    }
    return $result
}

$EnvFile = Join-Path $ScriptDir '.env'
$EnvExampleFile = Join-Path $ScriptDir '.env.example'

if (-not (Test-Path -LiteralPath $EnvFile)) {
    if (-not (Test-Path -LiteralPath $EnvExampleFile)) {
        Write-Host '[up] 错误：未找到 .env 与 .env.example。' -ForegroundColor Red
        exit 1
    }
    $newSecret = New-RandomSecretKey
    $content = Get-Content -LiteralPath $EnvExampleFile -Raw -Encoding UTF8
    if ($content -match '(?m)^[ \t]*SECRET_KEY[ \t]*=.*$') {
        $content = [regex]::Replace($content, '(?m)^[ \t]*SECRET_KEY[ \t]*=.*$', "SECRET_KEY=$newSecret")
    } else {
        $content = $content.TrimEnd() + "`nSECRET_KEY=$newSecret`n"
    }
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($EnvFile, $content, $utf8NoBom)
    Write-Host '[up] 未检测到 .env，已从 .env.example 自动创建并生成随机 SECRET_KEY。' -ForegroundColor Green
}

$DebugVal = (Get-DotEnvValue -Key 'DEBUG' -DefaultValue 'false').ToLowerInvariant()
$SecretVal = Get-DotEnvValue -Key 'SECRET_KEY' -DefaultValue ''
if ($DebugVal -ne 'true') {
    if ($SecretVal -eq '' -or $SecretVal -eq 'please-change-me' -or $SecretVal -eq 'change-me' -or $SecretVal.Length -lt 32) {
        Write-Host '[up] 错误：DEBUG=false 时 .env 中的 SECRET_KEY 不能使用默认占位值且长度须 >= 32 位。' -ForegroundColor Red
        Write-Host '[up] 请修改 .env 中的 SECRET_KEY（例如使用 python -c "import secrets; print(secrets.token_hex(24))" 生成）后重试。' -ForegroundColor Yellow
        exit 1
    }
}

$RawPort = Get-DotEnvValue -Key 'HTTP_PORT' -DefaultValue '80'
$ParsedPort = 0
if ([int]::TryParse($RawPort, [ref]$ParsedPort) -and $ParsedPort -ge 1 -and $ParsedPort -le 65535) {
    $HttpPort = $ParsedPort
} else {
    Write-Host "[up] 警告：.env 中 HTTP_PORT=""$RawPort"" 无效，已回退为 80。" -ForegroundColor Yellow
    $HttpPort = 80
}

$ShowDemo = (Get-DotEnvValue -Key 'SHOW_DEMO_CREDENTIALS' -DefaultValue 'false').ToLowerInvariant()

if ($HttpPort -eq 80) {
    $BaseUrl = 'http://localhost'
} else {
    $BaseUrl = "http://localhost:$HttpPort"
}

Write-Host '[up] 执行 docker compose up -d --build ...' -ForegroundColor Cyan
& docker compose up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Host '[up] 启动失败，请查看上方构建/启动日志。' -ForegroundColor Red
    exit $LASTEXITCODE
}

function Test-HttpReady {
    try {
        # Windows PowerShell 5.1 需要 -UseBasicParsing；PowerShell 7 中该参数兼容保留
        $resp = Invoke-WebRequest -Uri "$BaseUrl/nginx-health" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    } catch {
        return $false
    }
}

Write-Host -NoNewline '[up] 等待 nginx 就绪'
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    if (Test-HttpReady) {
        $ready = $true
        break
    }
    Write-Host -NoNewline '.'
    Start-Sleep -Seconds 2
}
Write-Host ''

if (-not $ready) {
    Write-Host "[up] 错误：等待 60 秒后仍无法访问 $BaseUrl/nginx-health，服务未就绪。" -ForegroundColor Red
    Write-Host '[up] 排查命令：docker compose ps；docker compose logs --tail=100 nginx api' -ForegroundColor Yellow
    exit 1
}

$demoBlock = ''
if ($ShowDemo -eq 'true') {
    $demoBlock = @"

  测试账号（仅演示/开发环境）
    管理员        admin  / admin123
    批发会员      member / member123
"@
}

$banner = @"
============================================================
  恒泰五金 · 服务已启动，访问地址如下
============================================================

  买家端（Web）   $BaseUrl/
  管理端（后台）  $BaseUrl/admin/
  REST API        $BaseUrl/api/
  上传图片        $BaseUrl/uploads/$demoBlock

  提示：首次启动若需要初始化演示数据，请在开发/测试环境执行：
    docker compose exec -e ALLOW_DEMO_SEED=true api python -m scripts.seed

  常用命令
    查看日志      docker compose logs -f nginx api
    查看状态      docker compose ps
    停止服务      docker compose down
============================================================
"@
Write-Host $banner
