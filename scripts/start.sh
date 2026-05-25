#!/bin/bash
set -e

PROJECT_DIR="$HOME/projects/AI_technology_Rader"
cd "$PROJECT_DIR"

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}╔══════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  AI Technology Intelligence Radar    ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════╝${NC}"
echo ""

# ── 1. 基础设施 ──
echo -e "[1/5] Starting PostgreSQL + Redis..."
docker compose up -d postgres redis 2>/dev/null
sleep 3

# ── 2. 数据库迁移 ──
echo "[2/5] Running database migrations..."
source .venv/bin/activate
alembic upgrade head 2>&1 | tail -2

# ── 3. 后端 API ──
echo "[3/5] Starting FastAPI on port 8000..."
nohup uvicorn api.app.main:app --host 0.0.0.0 --port 8000 --log-level warning \
    > /tmp/radar-api.log 2>&1 &
echo $! > /tmp/radar-api.pid
sleep 2

# ── 4. Celery Worker + Beat ──
echo "[4/5] Starting Celery worker + beat..."
nohup celery -A scheduler.celery_app worker -l info \
    > /tmp/radar-worker.log 2>&1 &
echo $! > /tmp/radar-worker.pid

nohup celery -A scheduler.celery_app beat -l info \
    > /tmp/radar-beat.log 2>&1 &
echo $! > /tmp/radar-beat.pid

# ── 5. 前端 ──
echo "[5/5] Starting Next.js on port 3000..."
cd web
nohup npm run dev > /tmp/radar-web.log 2>&1 &
echo $! > /tmp/radar-web.pid
cd "$PROJECT_DIR"
sleep 5

# ── 健康检查 ──
echo ""
echo -e "${GREEN}Service URLs:${NC}"
echo "  API:       http://localhost:8000"
echo "  API Docs:  http://localhost:8000/docs"
echo "  Frontend:  http://localhost:3000"
echo ""

API_OK=$(curl -s http://localhost:8000/health | grep -c '"ok"' 2>/dev/null || echo 0)
WEB_OK=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 2>/dev/null || echo "000")

if [ "$API_OK" -gt 0 ]; then
    echo -e "API:       ${GREEN}✓ OK${NC}"
else
    echo -e "API:       ${RED}✗ FAIL${NC} (check /tmp/radar-api.log)"
fi

if [ "$WEB_OK" = "200" ]; then
    echo -e "Frontend:  ${GREEN}✓ OK${NC}"
else
    echo -e "Frontend:  ${RED}✗ $WEB_OK${NC} (check /tmp/radar-web.log)"
fi

echo ""
echo "Logs: /tmp/radar-*.log"
echo "PIDs:  /tmp/radar-*.pid"
