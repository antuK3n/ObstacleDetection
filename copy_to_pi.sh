#!/bin/bash
# Copy all files to Pi and run setup
# Usage: bash copy_to_pi.sh <PI_IP> <PASSWORD>
# Example: bash copy_to_pi.sh 192.168.5.123 obstaclepi

PI_IP=${1:-192.168.5.123}
PI_PASS=${2:-obstaclepi}
PI_USER="pi"

echo "=== Copying files to Pi at $PI_IP ==="

# Copy setup script and run it
echo "[1/3] Running setup on Pi..."
sshpass -p "$PI_PASS" scp -o StrictHostKeyChecking=no setup_pi.sh $PI_USER@$PI_IP:~/
sshpass -p "$PI_PASS" ssh -o StrictHostKeyChecking=no $PI_USER@$PI_IP "bash ~/setup_pi.sh"

# Copy source files
echo "[2/3] Copying source files..."
sshpass -p "$PI_PASS" scp -o StrictHostKeyChecking=no src/*.py $PI_USER@$PI_IP:~/ObstacleDetection/src/

# Start server
echo "[3/3] Starting obstacle detection server..."
sshpass -p "$PI_PASS" ssh -o StrictHostKeyChecking=no $PI_USER@$PI_IP "cd ~/ObstacleDetection/src && nohup python3 stream_server.py -d ../models/midas_small.onnx > /tmp/stream.log 2>&1 &"

echo ""
echo "=== Done! ==="
echo "Open in browser: http://$PI_IP:8080"
