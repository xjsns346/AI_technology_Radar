#!/bin/bash
echo "Stopping all Tech Radar services..."

kill $(cat /tmp/radar-api.pid 2>/dev/null)    2>/dev/null && echo "  ✓ API stopped"
kill $(cat /tmp/radar-worker.pid 2>/dev/null) 2>/dev/null && echo "  ✓ Worker stopped"
kill $(cat /tmp/radar-beat.pid 2>/dev/null)   2>/dev/null && echo "  ✓ Beat stopped"
kill $(cat /tmp/radar-web.pid 2>/dev/null)    2>/dev/null && echo "  ✓ Frontend stopped"

cd ~/projects/AI_technology_Rader
docker compose down 2>/dev/null
echo "  ✓ Docker stopped"

rm -f /tmp/radar-*.pid /tmp/radar-*.log
echo "  ✓ Temp files cleaned"

echo ""
echo "All services stopped."
