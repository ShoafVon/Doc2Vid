#!/usr/bin/env bash
# Check status of all Doc2Vid services
# Usage: ./scripts/status.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

TTS_PID_FILE="$SCRIPT_DIR/.tts_service.pid"
WHISPER_PID_FILE="$SCRIPT_DIR/.whisper_service.pid"

check_service() {
    local name="$1"
    local port="$2"
    local pid_file="$3"
    local running=false

    # Check by port first (more reliable)
    local pid=$(lsof -t -i:$port 2>/dev/null || true)
    if [ -n "$pid" ]; then
        running=true
    fi

    if $running; then
        echo -e "  \033[32m●\033[0m $name (port $port) - Running (PID $pid)"
        # Quick health check
        local health=$(curl -s --max-time 2 http://localhost:$port/health 2>/dev/null || echo "")
        if [ -n "$health" ]; then
            echo -e "     Health: \033[32mOK\033[0m"
        else
            echo -e "     Health: \033[33mUnknown\033[0m"
        fi
    else
        echo -e "  \033[31m○\033[0m $name (port $port) - Stopped"
        if [ -f "$pid_file" ]; then
            rm -f "$pid_file"  # Clean stale PID file
        fi
    fi
}

echo "Doc2Vid Service Status"
echo "======================"
echo ""

check_service "TTS (CosyVoice)" 8080 "$TTS_PID_FILE"
check_service "Whisper (Align)" 8081 "$WHISPER_PID_FILE"

echo ""
echo "GPU Memory:"
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader 2>/dev/null | \
    awk -F',' '{printf "  Used: %s / Total: %s\n", $1, $2}' || echo "  (nvidia-smi not available)"

echo ""
echo "Quick commands:"
echo "  Start:    ./scripts/start_all.sh"
echo "  Stop:     ./scripts/stop_all.sh"
echo "  TTS Log:  tail -f ./scripts/.tts_service.log"
echo "  Whisper:  tail -f ./scripts/.whisper_service.log"
