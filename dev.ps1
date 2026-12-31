# 恒泰五金 · 本地非 Docker 一键开发启动脚本（Windows PowerShell 5.1 / PowerShell 7 通用）
# 用法：
#   .\dev.ps1                 # 启动后端(8000) + 买家端(5173) + 管理端(5174)
#   .\dev.ps1 -WithMp         # 额外启动小程序 H5(5175)
#   .\dev.ps1 -SkipMigrate    # 跳过 alembic upgrade head
#   若执行策略拦截：powershell -ExecutionPolicy Bypass -File .\dev.ps1

param(
    [switch]$WithMp,
    [switch]$SkipMigrate,
    [switch]$SkipDbCheck
)

$ErrorActionPreference = 'Stop'

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ScriptDir

$BackendDir = Join-Path $ScriptDir 'backend'
$ShopWebDir = Join-Path $ScriptDir 'frontend\shop-web'
$AdminWebDir = Join-Path $ScriptDir 'frontend\admin-web'
$MpShopDir = Join-Path $ScriptDir 'frontend\mp-shop'

function New-RandomSecretKey {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    return ([System.BitConverter]::ToString($bytes) -replace '-', '').ToLowerInvariant()
}

function Get-DotEnvValue {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string]$Key,
        [string]$DefaultValue = ''
    )
    $result = $DefaultValue
    if (-not (Test-Path -LiteralPath $FilePath)) {
        return $result
    }
    $lines = @(Get-Content -LiteralPath $FilePath -Encoding UTF8 -ErrorAction Stop)
    $pattern = "^(?:export\s+)?$([regex]::Escape($Key))\s*=(.*)$"
    foreach ($raw in $lines) {
        $line = "$raw".TrimStart([char]0xFEFF).Trim()
        if ($line -eq '' -or $line.StartsWith('#')) { continue }
        if ($line -notmatch $pattern) { continue }
        $value = $Matches[1]
        $commentIdx = $value.IndexOf('#')
        if ($commentIdx -ge 0) { $value = $value.Substring(0, $commentIdx) }
        $result = $value.Trim().Trim('"').Trim("'")
    }
    return $result
}

function Test-TcpPort {
    param([string]$HostName, [int]$Port, [int]$TimeoutMs = 1500)
    $targets = @()
    $ipObj = $null
    if ([System.Net.IPAddress]::TryParse($HostName, [ref]$ipObj)) {
        $targets = @($ipObj)
    } else {
        try {
            $all = [System.Net.Dns]::GetHostAddresses($HostName)
            # 优先尝试 IPv4（Docker 仅映射 127.0.0.1 时避免 ::1 抢先失败）
            $targets = @($all | Sort-Object { if ($_.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork) { 0 } else { 1 } })
        } catch {
            return $false
        }
    }
    foreach ($addr in $targets) {
        $client = New-Object System.Net.Sockets.TcpClient($addr.AddressFamily)
        try {
            $iar = $client.BeginConnect($addr, $Port, $null, $null)
            if ($iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) {
                $client.EndConnect($iar)
                return $true
            }
        } catch {
            # 继续尝试下一个解析地址
        } finally {
            $client.Close()
        }
    }
    return $false
}

function Test-HttpAlive {
    param([string]$Url)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2 -ErrorAction Stop
        return ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500)
    } catch {
        return $false
    }
}

# 1. 解析 Python 与 npm.cmd（使用 npm.cmd 避免 PowerShell 执行策略拦截 npm.ps1）
$VenvPython = Join-Path $BackendDir '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $VenvPython) {
    $PythonExe = $VenvPython
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $PythonExe = (Get-Command python).Source
    Write-Host '[dev] 提示：未检测到 backend\.venv，已回退使用全局 python。' -ForegroundColor Yellow
} else {
    Write-Host '[dev] 错误：未找到 Python，请先在 backend 目录创建 .venv 并安装依赖。' -ForegroundColor Red
    exit 1
}

$NpmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $NpmCmd) {
    $NpmCmd = Get-Command npm -ErrorAction SilentlyContinue
}
if (-not $NpmCmd) {
    Write-Host '[dev] 错误：未找到 npm，请先安装 Node.js 22+（推荐 Node.js 26 LTS）。' -ForegroundColor Red
    exit 1
}
$NpmExe = $NpmCmd.Source

# 2. 确保 backend/.env 存在（缺少时自动复制并生成开发用配置）
$BackendEnv = Join-Path $BackendDir '.env'
$BackendEnvExample = Join-Path $BackendDir '.env.example'
if (-not (Test-Path -LiteralPath $BackendEnv)) {
    if (-not (Test-Path -LiteralPath $BackendEnvExample)) {
        Write-Host '[dev] 错误：未找到 backend\.env 与 backend\.env.example。' -ForegroundColor Red
        exit 1
    }
    $newSecret = New-RandomSecretKey
    $content = Get-Content -LiteralPath $BackendEnvExample -Raw -Encoding UTF8
    $content = [regex]::Replace($content, '(?m)^[ \t]*DEBUG[ \t]*=.*$', 'DEBUG=true')
    $content = [regex]::Replace($content, '(?m)^[ \t]*SECRET_KEY[ \t]*=.*$', "SECRET_KEY=$newSecret")
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($BackendEnv, $content, $utf8NoBom)
    Write-Host '[dev] 未检测到 backend\.env，已自动创建（DEBUG=true + 随机 64 位 SECRET_KEY）。' -ForegroundColor Green
}

# 3. 检查 PostgreSQL 连通性
$DbUrl = Get-DotEnvValue -FilePath $BackendEnv -Key 'DATABASE_URL' -DefaultValue 'postgresql+psycopg://postgres:postgres@127.0.0.1:5432/hardware_shop'
$DbHost = '127.0.0.1'
$DbPort = 5432
if ($DbUrl -match '@([^:/?]+)(?::(\d+))?/') {
    $DbHost = $Matches[1]
    if ($Matches[2]) { $DbPort = [int]$Matches[2] }
}

if (-not $SkipDbCheck) {
    if (-not (Test-TcpPort -HostName $DbHost -Port $DbPort)) {
        $devCompose = Join-Path $ScriptDir 'docker-compose.dev.yml'
        $canAutoStartDb = ($DbHost -eq 'localhost' -or $DbHost -eq '127.0.0.1') `
            -and (Test-Path -LiteralPath $devCompose) `
            -and (Get-Command docker -ErrorAction SilentlyContinue)
        if ($canAutoStartDb) {
            Write-Host "[dev] 未检测到本机 PostgreSQL（${DbHost}:${DbPort}），尝试仅拉起 Compose db 容器并映射 127.0.0.1:${DbPort} ..." -ForegroundColor Cyan
            $env:POSTGRES_DEV_PORT = "$DbPort"
            & docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db
            if ($LASTEXITCODE -eq 0) {
                Write-Host -NoNewline '[dev] 等待 PostgreSQL 就绪'
                for ($i = 0; $i -lt 15; $i++) {
                    if (Test-TcpPort -HostName $DbHost -Port $DbPort) { break }
                    Write-Host -NoNewline '.'
                    Start-Sleep -Seconds 1
                }
                Write-Host ''
            }
        }
        if (-not (Test-TcpPort -HostName $DbHost -Port $DbPort)) {
            Write-Host "[dev] 警告：无法连接 PostgreSQL（${DbHost}:${DbPort}），数据库接口将不可用。" -ForegroundColor Yellow
            Write-Host '[dev] 请先启动本机 PostgreSQL 服务，或执行：docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d db' -ForegroundColor Yellow
            Write-Host '[dev] 若仅想先预览前端页面，可加参数：.\dev.ps1 -SkipDbCheck -SkipMigrate' -ForegroundColor Yellow
            exit 1
        }
    }
}

# 4. 自动执行 Alembic 迁移
if (-not $SkipMigrate) {
    Write-Host '[dev] 检查并执行数据库迁移 (alembic upgrade head) ...' -ForegroundColor Cyan
    Push-Location -LiteralPath $BackendDir
    try {
        & $PythonExe -m alembic upgrade head
        if ($LASTEXITCODE -ne 0) {
            Write-Host '[dev] 错误：alembic upgrade head 失败，请检查数据库连接与迁移日志。' -ForegroundColor Red
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}

# 5. 检查前端 node_modules
$Frontends = @(
    @{ Name = 'shop-web'; Dir = $ShopWebDir; Args = @('run', 'dev', '--', '--host', '127.0.0.1'); Url = 'http://127.0.0.1:5173/' },
    @{ Name = 'admin-web'; Dir = $AdminWebDir; Args = @('run', 'dev', '--', '--host', '127.0.0.1'); Url = 'http://127.0.0.1:5174/admin/' }
)
if ($WithMp) {
    $Frontends += @{ Name = 'mp-shop'; Dir = $MpShopDir; Args = @('run', 'dev:h5', '--', '--host', '127.0.0.1'); Url = 'http://127.0.0.1:5175/' }
}

foreach ($fe in $Frontends) {
    if (-not (Test-Path -LiteralPath (Join-Path $fe.Dir 'node_modules'))) {
        Write-Host "[dev] 错误：frontend\$($fe.Name)\node_modules 不存在，请先在该目录运行 npm ci。" -ForegroundColor Red
        exit 1
    }
}

$LogDir = Join-Path $ScriptDir '.dev-logs'
New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$Procs = @()

function Stop-DevChildren {
    foreach ($p in $Procs) {
        if ($null -ne $p -and -not $p.HasExited) {
            try {
                & taskkill /PID $p.Id /T /F 2>&1 | Out-Null
            } catch {
                try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
            }
        }
    }
}

try {
    Write-Host '[dev] 启动后端 API (127.0.0.1:8000) ...' -ForegroundColor Cyan
    $apiProc = Start-Process -FilePath $PythonExe `
        -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000') `
        -WorkingDirectory $BackendDir `
        -NoNewWindow -PassThru `
        -RedirectStandardOutput (Join-Path $LogDir 'api.out.log') `
        -RedirectStandardError (Join-Path $LogDir 'api.err.log')
    $Procs += $apiProc

    foreach ($fe in $Frontends) {
        Write-Host "[dev] 启动 $($fe.Name) ($($fe.Url)) ..." -ForegroundColor Cyan
        $p = Start-Process -FilePath $NpmExe `
            -ArgumentList $fe.Args `
            -WorkingDirectory $fe.Dir `
            -NoNewWindow -PassThru `
            -RedirectStandardOutput (Join-Path $LogDir "$($fe.Name).out.log") `
            -RedirectStandardError (Join-Path $LogDir "$($fe.Name).err.log")
        $Procs += $p
    }

    $Checks = @(@{ Name = 'api'; Url = 'http://127.0.0.1:8000/livez' }) + $Frontends
    Write-Host -NoNewline '[dev] 等待所有本地开发服务就绪'
    $allReady = $false
    for ($i = 0; $i -lt 30; $i++) {
        $pending = @()
        foreach ($c in $Checks) {
            if (-not (Test-HttpAlive -Url $c.Url)) {
                $pending += $c.Name
            }
        }
        if ($pending.Count -eq 0) {
            $allReady = $true
            break
        }
        Write-Host -NoNewline '.'
        Start-Sleep -Seconds 2
    }
    Write-Host ''

    if (-not $allReady) {
        Write-Host "[dev] 错误：等待 60 秒后仍有服务未就绪（$($pending -join ', ')），请查看 .dev-logs\ 下日志。" -ForegroundColor Red
        exit 1
    }

    $mpLine = ''
    if ($WithMp) {
        $mpLine = "  小程序 H5         http://127.0.0.1:5175/`r`n"
    }

    $banner = @"
============================================================
  恒泰五金 · 本地开发服务已启动（非 Docker），访问地址如下
============================================================

  买家端首页        http://127.0.0.1:5173/
  管理后台          http://127.0.0.1:5174/admin/
$mpLine  后端 Swagger 文档 http://127.0.0.1:8000/docs
  后端健康检查      http://127.0.0.1:8000/healthz
  日志目录          .dev-logs\

  开发测试账号（需已执行种子脚本）
    管理员          admin  / admin123
    批发会员        member / member123

  按 Ctrl+C 一键停止全部本地开发服务
============================================================
"@
    Write-Host $banner -ForegroundColor Green

    function Format-LogTimestamp {
        param([string]$IsoTs)
        if (-not [string]::IsNullOrWhiteSpace($IsoTs)) {
            try {
                return [DateTimeOffset]::Parse($IsoTs).ToLocalTime().ToString('HH:mm:ss')
            } catch {}
        }
        return (Get-Date).ToString('HH:mm:ss')
    }

    function Read-NewCompleteLines {
        param(
            [Parameter(Mandatory = $true)][string]$FilePath,
            [Parameter(Mandatory = $true)][ref]$Offset
        )
        if (-not (Test-Path -LiteralPath $FilePath)) {
            return @()
        }
        $fs = $null
        try {
            $fs = New-Object System.IO.FileStream(
                $FilePath,
                [System.IO.FileMode]::Open,
                [System.IO.FileAccess]::Read,
                ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete)
            )
            if ($fs.Length -lt $Offset.Value) {
                $Offset.Value = 0L
            }
            if ($fs.Length -le $Offset.Value) {
                return @()
            }
            [void]$fs.Seek($Offset.Value, [System.IO.SeekOrigin]::Begin)
            $toRead = [int]([Math]::Min(1048576L, ($fs.Length - $Offset.Value)))
            $buf = New-Object byte[] $toRead
            $read = $fs.Read($buf, 0, $toRead)
            if ($read -le 0) {
                return @()
            }
            $lastLf = [Array]::LastIndexOf($buf, [byte]10, $read - 1)
            if ($lastLf -lt 0) {
                return @()
            }
            $chunkLen = $lastLf + 1
            $Offset.Value += $chunkLen
            $text = [System.Text.Encoding]::UTF8.GetString($buf, 0, $chunkLen)
            return @($text.TrimEnd("`r", "`n") -split "`r?`n")
        } catch {
            return @()
        } finally {
            if ($null -ne $fs) { $fs.Dispose() }
        }
    }

    function Write-ApiLogLine {
        param(
            [Parameter(Mandatory = $true)][string]$Line,
            [switch]$IsStderr
        )
        $trimmed = $Line.TrimEnd("`r")
        if ([string]::IsNullOrWhiteSpace($trimmed)) {
            return
        }
        if ($trimmed.StartsWith('{')) {
            try {
                $obj = $trimmed | ConvertFrom-Json -ErrorAction Stop
                $tsStr = Format-LogTimestamp "$($obj.ts)"
                if ($obj.message -eq 'http_request' -and $null -ne $obj.status_code) {
                    $status = [int]$obj.status_code
                    $method = "$($obj.method)"
                    $path = "$($obj.path)"
                    $ms = ''
                    if ($null -ne $obj.duration_ms) {
                        $ms = (' ({0:0.0}ms)' -f [double]$obj.duration_ms)
                    }
                    $reqPart = ''
                    $rid = "$($obj.request_id)"
                    if ($rid -and $rid -ne '-') {
                        $shortId = if ($rid.Length -gt 8) { $rid.Substring(0, 8) } else { $rid }
                        $reqPart = " req=$shortId"
                    }
                    $color = if ($status -ge 500) { 'Red' } elseif ($status -ge 400) { 'Yellow' } elseif ($status -ge 300) { 'Cyan' } elseif ($status -ge 200) { 'Green' } else { 'Gray' }
                    Write-Host "[$tsStr] $status $method $path$ms$reqPart" -ForegroundColor $color
                    return
                }
                $level = "$($obj.level)".ToUpperInvariant()
                $msg = "$($obj.message)"
                $lvlColor = if ($level -in @('ERROR', 'CRITICAL')) { 'Red' } elseif ($level -eq 'WARNING') { 'Yellow' } else { 'DarkGray' }
                Write-Host "[$tsStr] [$level] $msg" -ForegroundColor $lvlColor
                if ($obj.exc_info) {
                    Write-Host "$($obj.exc_info)" -ForegroundColor Red
                }
                return
            } catch {}
        }

        if ($IsStderr) {
            if ($trimmed -match '^(INFO:|====|----|  恒泰五金|  API 根路径|  Swagger 接口文档|  ReDoc 接口文档|  健康检查|  前端页面|  买家端 shop-web|  管理端 admin-web|  小程序 mp-shop)') {
                return
            }
            if ($trimmed -match '^WARNING:') {
                Write-Host $trimmed -ForegroundColor Yellow
            } else {
                Write-Host $trimmed -ForegroundColor Red
            }
            return
        }

        # api.out.log：过滤 uvicorn 常规 INFO 访问日志（已通过 JSON http_request 渲染）
        if ($trimmed -match '^INFO:\s+') {
            return
        }
        if ($trimmed -match '^WARNING:') {
            Write-Host $trimmed -ForegroundColor Yellow
        } elseif ($trimmed -match '^(ERROR|CRITICAL|Traceback|  File )') {
            Write-Host $trimmed -ForegroundColor Red
        } else {
            Write-Host $trimmed -ForegroundColor DarkGray
        }
    }

    $ApiOutLog = Join-Path $LogDir 'api.out.log'
    $ApiErrLog = Join-Path $LogDir 'api.err.log'
    [long]$apiOutOffset = if (Test-Path -LiteralPath $ApiOutLog) { (Get-Item -LiteralPath $ApiOutLog).Length } else { 0L }
    [long]$apiErrOffset = if (Test-Path -LiteralPath $ApiErrLog) { (Get-Item -LiteralPath $ApiErrLog).Length } else { 0L }

    while ($true) {
        $outLines = Read-NewCompleteLines -FilePath $ApiOutLog -Offset ([ref]$apiOutOffset)
        foreach ($ln in $outLines) {
            Write-ApiLogLine -Line $ln
        }
        $errLines = Read-NewCompleteLines -FilePath $ApiErrLog -Offset ([ref]$apiErrOffset)
        foreach ($ln in $errLines) {
            Write-ApiLogLine -Line $ln -IsStderr
        }
        foreach ($p in $Procs) {
            if ($p.HasExited) {
                Write-Host "[dev] 检测到子进程 (PID $($p.Id)) 异常退出，退出码 $($p.ExitCode)，请查看 .dev-logs\ 日志。" -ForegroundColor Red
                exit 1
            }
        }
        Start-Sleep -Milliseconds 250
    }
} finally {
    Write-Host ''
    Write-Host '[dev] 正在停止所有本地开发服务 ...' -ForegroundColor Yellow
    Stop-DevChildren
    Write-Host '[dev] 已全部停止。' -ForegroundColor Green
}
