#!/usr/bin/env bash
# App Review Insights 一键启动脚本（macOS / Linux）
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

# 1. Python 虚拟环境
VENV="$ROOT/backend/.venv"
PY="$VENV/bin/python"
if [ ! -f "$PY" ]; then
  echo "[1/4] 创建 Python 虚拟环境..."
  python3 -m venv "$VENV"
else
  echo "[1/4] 虚拟环境已存在，跳过"
fi

# 2. 安装后端依赖
echo "[2/4] 安装后端依赖..."
"$PY" -m pip install -r "$ROOT/backend/requirements.txt" -q -i https://pypi.tuna.tsinghua.edu.cn/simple --timeout 60

# 3. 构建前端
FRONTEND="$ROOT/frontend"
if [ ! -d "$FRONTEND/node_modules" ]; then
  echo "[3/4] 安装前端依赖..."
  (cd "$FRONTEND" && npm install)
else
  echo "[3/4] 前端依赖已存在，跳过安装"
fi
echo "[3/4] 构建前端..."
(cd "$FRONTEND" && npm run build)

# 4. 启动后端
echo "[4/4] 启动后端：http://127.0.0.1:8000"
(cd "$ROOT/backend" && "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000)
