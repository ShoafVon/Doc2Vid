#!/usr/bin/env bash
# Start all GPU services (TTS + Whisper)
# Usage: ./scripts/start_all.sh

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "Starting all Doc2Vid services..."
echo "================================"

echo ""
echo "[1/2] Starting TTS service..."
"$SCRIPT_DIR/start_tts.sh"

echo ""
echo "[2/2] Starting Whisper service..."
"$SCRIPT_DIR/start_whisper.sh"

echo ""
echo "================================"
echo "All services started successfully!"
echo ""
echo "  TTS:      http://localhost:8080"
echo "  Whisper:  http://localhost:8081"
echo ""
echo "Stop with: ./scripts/stop_all.sh"
echo "Status:    ./scripts/status.sh"
