#!/usr/bin/env bash
# Start Whisper Align API Service (port 8081)
# Usage: ./scripts/start_whisper.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$SCRIPT_DIR/.whisper_service.pid"
LOG_FILE="$SCRIPT_DIR/.whisper_service.log"

# Check conda environment exists
CONDA_ENV="doc2vid-tts"
if ! conda env list | grep -q "$CONDA_ENV"; then
    echo "ERROR: conda environment '$CONDA_ENV' not found."
    echo "Run: conda create -n $CONDA_ENV python=3.11"
    exit 1
fi

# Check if already running
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "Whisper service already running (PID $(cat "$PID_FILE"))"
    exit 0
fi

# Start service
echo "Starting Whisper Align service on port 8081..."
echo "  Log: $LOG_FILE"

eval "$(conda shell.bash hook)"
conda activate $CONDA_ENV

PYTHONPATH="$PROJECT_DIR/server" \
nohup conda run -n $CONDA_ENV python -m uvicorn app.services.align_server:app \
    --port 8081 --host 0.0.0.0 \
    > "$LOG_FILE" 2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

# Wait for service to be ready
echo "Waiting for service to start..."
for i in $(seq 1 90); do
    if curl -s http://localhost:8081/health >/dev/null 2>&1; then
        echo "Whisper service started successfully (PID $PID)"
        curl -s http://localhost:8081/health | python3 -m json.tool 2>/dev/null || true
        exit 0
    fi
    sleep 1
done

echo "ERROR: Service failed to start within 90 seconds (model loading takes time)"
echo "Check log: $LOG_FILE"
exit 1
