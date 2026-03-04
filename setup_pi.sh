#!/bin/bash
# Quick setup script for Obstacle Detection on Raspberry Pi
# Run this after reflashing: bash setup_pi.sh

set -e

echo "=== Obstacle Detection Setup ==="

# Update system
echo "[1/5] Updating system..."
sudo apt-get update

# Install dependencies
echo "[2/5] Installing dependencies..."
sudo apt-get install -y python3-opencv espeak bluez-alsa-utils fswebcam

# Create project directories
echo "[3/5] Creating directories..."
mkdir -p ~/ObstacleDetection/src
mkdir -p ~/ObstacleDetection/models

# Download MiDaS ONNX model
echo "[4/5] Downloading MiDaS depth model (64MB)..."
wget -q --show-progress -O ~/ObstacleDetection/models/midas_small.onnx \
    'https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx'

echo "[5/5] Setup complete!"
echo ""
echo "Now copy the source files from your Mac:"
echo "  scp src/*.py pi@<PI_IP>:~/ObstacleDetection/src/"
echo ""
echo "Then run:"
echo "  cd ~/ObstacleDetection/src && python3 stream_server.py -d ../models/midas_small.onnx"
