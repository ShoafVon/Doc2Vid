#!/usr/bin/env bash
# Start CosyVoice TTS API Service (port 8080)
# Usage: ./scripts/start_tts.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
COSYVOICE_DIR="$PROJECT_DIR/server/vendor/CosyVoice"
MODEL_DIR="$COSYVOICE_DIR/pretrained_models/CosyVoice-300M-SFT"
MATCHA_PATH="$COSYVOICE_DIR/third_party/Matcha-TTS"
PID_FILE="$SCRIPT_DIR/.tts_service.pid"
LOG_FILE="$SCRIPT_DIR/.tts_service.log"

# Check conda environment exists
CONDA_ENV="doc2vid-tts"
if ! conda env list | grep -q "$CONDA_ENV"; then
    echo "ERROR: conda environment '$CONDA_ENV' not found."
    echo "Run: conda create -n $CONDA_ENV python=3.11"
    exit 1
fi

# Check if model exists
if [ ! -d "$MODEL_DIR" ]; then
    echo "ERROR: CosyVoice model not found at $MODEL_DIR"
    echo "Download with: modelscope download iic/CosyVoice-300M-SFT $MODEL_DIR"
    exit 1
fi

# Check if already running
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "TTS service already running (PID $(cat "$PID_FILE"))"
    exit 0
fi

# Start service
echo "Starting CosyVoice TTS service on port 8080..."
echo "  Model: $MODEL_DIR"
echo "  Log: $LOG_FILE"

eval "$(conda shell.bash hook)"
conda activate $CONDA_ENV

PYTHONPATH="$PROJECT_DIR/server:$MATCHA_PATH" \
COSYVOICE_DIR="$COSYVOICE_DIR" \
COSYVOICE_MODEL="$MODEL_DIR" \
nohup conda run -n $CONDA_ENV python -m uvicorn app.services.tts_server:app \
    --port 8080 --host 0.0.0.0 \
    > "$LOG_FILE" 2>&1 &

PID=$!
echo "$PID" > "$PID_FILE"

# Wait for service to be ready
echo "Waiting for service to start..."
for i in $(seq 1 60); do
    if curl -s http://localhost:8080/health >/dev/null 2>&1; then
        echo "TTS service started successfully (PID $PID)"
        curl -s http://localhost:8080/health | python3 -m json.tool 2>/dev/null || true
        exit 0
    fi
    sleep 1
done

echo "ERROR: Service failed to start within 60 seconds"
echo "Check log: $LOG_FILE"
exit 1
