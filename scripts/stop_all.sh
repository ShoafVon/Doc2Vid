#!/usr/bin/env bash
# Stop all GPU services (TTS + Whisper)
# Usage: ./scripts/stop_all.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

TTS_PID_FILE="$SCRIPT_DIR/.tts_service.pid"
WHISPER_PID_FILE="$SCRIPT_DIR/.whisper_service.pid"

stop_service() {
    local pid_file="$1"
    local name="$2"
    local timeout=15

    if [ ! -f "$pid_file" ]; then
        # Try to find by port as fallback
        local port=""
        if [ "$name" = "TTS" ]; then port=8080; else port=8081; fi
        local pid=$(lsof -t -i:$port 2>/dev/null || true)
        if [ -z "$pid" ]; then
            echo "  $name: not running"
            return 0
        fi
        echo "  $name: found on port $port (PID $pid)"
        echo "$pid" > "$pid_file"
        pid_file="$pid_file"
    fi

    local pid=$(cat "$pid_file")

    if ! kill -0 "$pid" 2>/dev/null; then
        echo "  $name: not running (stale PID file)"
        rm -f "$pid_file"
        return 0
    fi

    echo "  $name: stopping (PID $pid)..."
    kill "$pid" 2>/dev/null || true

    # Wait for graceful shutdown
    local waited=0
    while kill -0 "$pid" 2>/dev/null && [ $waited -lt $timeout ]; do
        sleep 1
        waited=$((waited + 1))
    done

    # Force kill if still running
    if kill -0 "$pid" 2>/dev/null; then
        echo "  $name: force killing..."
        kill -9 "$pid" 2>/dev/null || true
    fi

    rm -f "$pid_file"
    echo "  $name: stopped"
}

echo "Stopping all Doc2Vid services..."

stop_service "$TTS_PID_FILE" "TTS"
stop_service "$WHISPER_PID_FILE" "Whisper"

echo "All services stopped."
