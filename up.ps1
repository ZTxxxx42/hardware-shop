# 恒泰五金 · 一键启动并打印访问信息（Windows PowerShell 5.1 / PowerShell 7 通用）
# 用法：
#   .\up.ps1
#   若执行策略拦截：powershell -ExecutionPolicy Bypass -File .\up.ps1
# 说明：执行 docker compose up -d --build，短暂等待 nginx 就绪后，
#       在终端打印与 nginx 容器启动横幅一致的访问地址与测试账号。

$ErrorActionPreference = 'Stop'

# 切换到脚本所在仓库根目录
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $ScriptDir

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host '[up] 未找到 docker 命令，请先安装并启动 Docker Desktop。' -ForegroundColor Red
    exit 1
}

# 从 .env 读取 HTTP_PORT（兼容注释、空行、CRLF、引号与行尾注释），缺省 80
function Get-HttpPort {
    $port = 80
    $envFile = Join-Path $ScriptDir '.env'
    if (-not (Test-Path -LiteralPath $envFile)) {
        return $port
    }
    $lines = @(Get-Content -LiteralPath $envFile -Encoding UTF8 -ErrorAction Stop)
    foreach ($raw in $lines) {
        $line = "$raw".TrimStart([char]0xFEFF).Trim()
        if ($line -eq '' -or $line.StartsWith('#')) {
            continue
        }
        if ($line -notmatch '^(?:export\s+)?HTTP_PORT\s*=(.*)$') {
            continue
        }
        $value = $Matches[1]
        $commentIdx = $value.IndexOf('#')
        if ($commentIdx -ge 0) {
            $value = $value.Substring(0, $commentIdx)
        }
        $value = $value.Trim().Trim('"').Trim("'")
        if ($value -eq '') {
            continue
        }
        $parsed = 0
        if ([int]::TryParse($value, [ref]$parsed) -and $parsed -ge 1 -and $parsed -le 65535) {
            $port = $parsed
        } else {
            Write-Host "[up] 警告：.env 中 HTTP_PORT=""$value"" 无效，已回退为 80。" -ForegroundColor Yellow
            $port = 80
        }
    }
    return $port
}

$HttpPort = Get-HttpPort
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
        $resp = Invoke-WebRequest -Uri "$BaseUrl/" -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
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
    Write-Host "[up] 警告：等待 60 秒后仍无法访问 $BaseUrl/，容器可能仍在启动或构建未完成。" -ForegroundColor Yellow
    Write-Host '[up] 排查命令：docker compose ps；docker compose logs --tail=100 nginx api' -ForegroundColor Yellow
}

$banner = @"
============================================================
  恒泰五金 · 服务已启动，访问地址如下
============================================================

  买家端（Web）   $BaseUrl/
  管理端（后台）  $BaseUrl/admin/
  REST API        $BaseUrl/api/
  上传图片        $BaseUrl/uploads/

  测试账号
    管理员        admin  / admin123
    批发会员      member / member123

  提示：首次启动若没有商品或测试账号数据，请执行：
    docker compose exec api python -m scripts.seed
  （或在 .env 中设置 SEED_DATA=true 后重新启动）

  常用命令
    查看日志      docker compose logs -f nginx api
    查看状态      docker compose ps
    停止服务      docker compose down
============================================================
"@
Write-Host $banner
