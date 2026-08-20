# App Review Insights 一键启动脚本（Windows PowerShell）
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

# 1. Python 虚拟环境
$venv = Join-Path $root "backend\.venv"
$py = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "[1/4] 创建 Python 虚拟环境..."
    python -m venv $venv
} else {
    Write-Host "[1/4] 虚拟环境已存在，跳过"
}

# 2. 安装后端依赖
Write-Host "[2/4] 安装后端依赖..."
& $py -m pip install -r (Join-Path $root "backend\requirements.txt") -q -i https://pypi.tuna.tsinghua.edu.cn/simple --timeout 60

# 3. 构建前端
$frontend = Join-Path $root "frontend"
if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "[3/4] 安装前端依赖..."
    Push-Location $frontend
    npm install
    Pop-Location
} else {
    Write-Host "[3/4] 前端依赖已存在，跳过安装"
}
Write-Host "[3/4] 构建前端..."
Push-Location $frontend
npm run build
Pop-Location

# 4. 启动后端
Write-Host "[4/4] 启动后端：http://127.0.0.1:8000"
Push-Location (Join-Path $root "backend")
& $py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
Pop-Location
