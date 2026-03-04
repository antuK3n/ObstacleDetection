"""
Obstacle Detection Server
Ultrasonic sensors + Camera + Bluetooth TTS alerts
"""

import RPi.GPIO as GPIO
import cv2
import time
import json
import subprocess
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from threading import Thread, Lock
import socket

# Distance thresholds (cm)
DANGER_DISTANCE = 70    # "obstacle" alert
WARNING_DISTANCE = 140  # "caution" alert

# GPIO pins
LEFT_TRIG = 17
LEFT_ECHO = 27
RIGHT_TRIG = 23
RIGHT_ECHO = 24

# Global data
sensor_data = {"left": -1, "right": -1}
current_frame = None
frame_lock = Lock()

# Sound files mapping
SOUNDS = {
    'obstacle left': '/home/pi/sounds/obstacle_left.wav',
    'obstacle right': '/home/pi/sounds/obstacle_right.wav',
    'obstacle ahead': '/home/pi/sounds/obstacle_ahead.wav',
    'caution left': '/home/pi/sounds/caution_left.wav',
    'caution right': '/home/pi/sounds/caution_right.wav',
    'caution ahead': '/home/pi/sounds/caution_ahead.wav',
}

# Alert state
last_alert_time = 0
ALERT_COOLDOWN = 3.0  # seconds between alerts


def play_alert(alert_name):
    """Play pre-recorded alert sound."""
    global last_alert_time

    current_time = time.time()

    # Global cooldown - don't spam
    if current_time - last_alert_time < ALERT_COOLDOWN:
        return False

    if alert_name not in SOUNDS:
        return False

    last_alert_time = current_time

    # Play in background via PulseAudio (Bluetooth)
    def _play():
        try:
            subprocess.run(['paplay', SOUNDS[alert_name]],
                         capture_output=True, timeout=5)
        except:
            pass

    Thread(target=_play, daemon=True).start()
    return True



def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(LEFT_TRIG, GPIO.OUT)
    GPIO.setup(LEFT_ECHO, GPIO.IN)
    GPIO.setup(RIGHT_TRIG, GPIO.OUT)
    GPIO.setup(RIGHT_ECHO, GPIO.IN)
    GPIO.output(LEFT_TRIG, False)
    GPIO.output(RIGHT_TRIG, False)


def get_distance(trig, echo):
    GPIO.output(trig, True)
    time.sleep(0.00001)
    GPIO.output(trig, False)

    timeout = time.time() + 0.1
    pulse_start = time.time()
    while GPIO.input(echo) == 0:
        pulse_start = time.time()
        if time.time() > timeout:
            return -1

    timeout = time.time() + 0.1
    pulse_end = time.time()
    while GPIO.input(echo) == 1:
        pulse_end = time.time()
        if time.time() > timeout:
            return -1

    distance = (pulse_end - pulse_start) * 17150
    return round(distance, 1)


def sensor_loop():
    global sensor_data
    while True:
        left = get_distance(LEFT_TRIG, LEFT_ECHO)
        right = get_distance(RIGHT_TRIG, RIGHT_ECHO)
        sensor_data = {"left": left, "right": right}

        # Check for obstacles and play alert
        left_danger = 0 < left < DANGER_DISTANCE
        right_danger = 0 < right < DANGER_DISTANCE
        left_warning = DANGER_DISTANCE <= left < WARNING_DISTANCE
        right_warning = DANGER_DISTANCE <= right < WARNING_DISTANCE

        # Priority: danger > warning, both > single
        if left_danger and right_danger:
            play_alert("obstacle ahead")
        elif left_danger:
            play_alert("obstacle left")
        elif right_danger:
            play_alert("obstacle right")
        elif left_warning and right_warning:
            play_alert("caution ahead")
        elif left_warning:
            play_alert("caution left")
        elif right_warning:
            play_alert("caution right")

        time.sleep(0.1)


def camera_loop():
    global current_frame
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)
    cap.set(cv2.CAP_PROP_FPS, 15)

    frame_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            time.sleep(0.1)
            continue

        frame_count += 1

        with frame_lock:
            current_frame = frame.copy()

        time.sleep(0.066)  # ~15 FPS


def bt_scan():
    """Scan for Bluetooth devices."""
    try:
        subprocess.run(['bluetoothctl', 'power', 'on'], capture_output=True, timeout=5)
        subprocess.run(['bluetoothctl', 'agent', 'NoInputNoOutput'], capture_output=True, timeout=5)
        subprocess.run(['bluetoothctl', 'default-agent'], capture_output=True, timeout=5)

        # Start scan with longer timeout
        scan_proc = subprocess.Popen(
            ['bluetoothctl', '--timeout', '10', 'scan', 'on'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        scan_proc.wait(timeout=15)

        # Get devices
        result = subprocess.run(['bluetoothctl', 'devices'], capture_output=True, text=True, timeout=5)
        devices = []
        for line in result.stdout.strip().split('\n'):
            if line.startswith('Device '):
                parts = line.split(' ', 2)
                if len(parts) >= 3:
                    devices.append({'mac': parts[1], 'name': parts[2]})
        return devices
    except:
        return []


def bt_pair(mac):
    """Pair and connect to a Bluetooth device."""
    try:
        subprocess.run(['bluetoothctl', 'power', 'on'], capture_output=True, timeout=5)
        subprocess.run(['bluetoothctl', 'agent', 'NoInputNoOutput'], capture_output=True, timeout=5)
        subprocess.run(['bluetoothctl', 'default-agent'], capture_output=True, timeout=5)

        # Trust, pair, connect
        subprocess.run(['bluetoothctl', 'trust', mac], capture_output=True, timeout=10)
        subprocess.run(['bluetoothctl', 'pair', mac], capture_output=True, timeout=15)
        result = subprocess.run(['bluetoothctl', 'connect', mac], capture_output=True, text=True, timeout=15)

        return 'successful' in result.stdout.lower() or 'connected' in result.stdout.lower()
    except:
        return False


def bt_status():
    """Get current Bluetooth connection status."""
    try:
        result = subprocess.run(['bluetoothctl', 'info'], capture_output=True, text=True, timeout=5)
        if 'Connected: yes' in result.stdout:
            for line in result.stdout.split('\n'):
                if 'Name:' in line:
                    return {'connected': True, 'name': line.split('Name:')[1].strip()}
        return {'connected': False, 'name': None}
    except:
        return {'connected': False, 'name': None}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            html = """<!DOCTYPE html>
<html>
<head>
    <title>Obstacle Detection</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: #1a1a2e;
            color: white;
            font-family: 'Segoe UI', Arial, sans-serif;
            min-height: 100vh;
            padding: 20px;
            text-align: center;
        }
        h1 {
            color: #ffeb3b;
            margin-bottom: 20px;
            font-size: 28px;
        }
        .video-container {
            background: #16213e;
            border-radius: 15px;
            padding: 15px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            display: inline-block;
            margin-bottom: 20px;
        }
        .video-container img {
            border-radius: 10px;
            max-width: 100%;
            width: 480px;
        }
        .sensors {
            display: flex;
            gap: 20px;
            justify-content: center;
            margin-bottom: 20px;
        }
        .sensor {
            background: #16213e;
            border-radius: 15px;
            padding: 20px;
            width: 150px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        .sensor h2 {
            font-size: 14px;
            color: #888;
            margin-bottom: 10px;
        }
        .distance {
            font-size: 36px;
            font-weight: bold;
        }
        .unit { color: #666; font-size: 14px; }
        .status {
            margin-top: 10px;
            padding: 5px 10px;
            border-radius: 10px;
            font-size: 12px;
            font-weight: bold;
        }
        .safe { background: #00c853; color: #000; }
        .warning { background: #ffab00; color: #000; }
        .danger { background: #ff1744; color: #fff; }

        .top-view {
            margin-top: 20px;
            background: #16213e;
            border-radius: 15px;
            padding: 20px;
        }
        .top-view h2 {
            color: #888;
            font-size: 14px;
            margin-bottom: 15px;
        }
        .glasses {
            position: relative;
            width: 280px;
            height: 180px;
            margin: 0 auto;
        }
        .frame {
            position: absolute;
            top: 10px;
            left: 40px;
            width: 200px;
            height: 35px;
            border: 3px solid #444;
            border-radius: 20px;
        }
        .lens {
            position: absolute;
            top: 15px;
            width: 70px;
            height: 25px;
            background: rgba(0,217,255,0.1);
            border: 2px solid #00d9ff;
            border-radius: 12px;
        }
        .lens.left { left: 50px; }
        .lens.right { left: 160px; }
        .beam {
            position: absolute;
            top: 40px;
            width: 4px;
            height: 120px;
            transform-origin: top center;
            opacity: 0.8;
            border-radius: 2px;
        }
        .beam.left {
            left: 85px;
            transform: rotate(-25deg);
        }
        .beam.right {
            left: 195px;
            transform: rotate(25deg);
        }
        .obstacle {
            position: absolute;
            width: 16px;
            height: 16px;
            border-radius: 50%;
            transform: translate(-50%, -50%);
            box-shadow: 0 0 10px currentColor;
        }
        .obstacle.left { left: 40px; }
        .obstacle.right { left: 240px; }
    </style>
</head>
<body>
    <h1>Obstacle Detection</h1>

    <div class="video-container">
        <img src="/stream" alt="Camera">
    </div>

    <div class="sensors">
        <div class="sensor">
            <h2>LEFT</h2>
            <div class="distance" id="left">--</div>
            <div class="unit">cm</div>
            <div class="status" id="left-status">--</div>
        </div>
        <div class="sensor">
            <h2>RIGHT</h2>
            <div class="distance" id="right">--</div>
            <div class="unit">cm</div>
            <div class="status" id="right-status">--</div>
        </div>
    </div>

    <div class="top-view">
        <h2>TOP VIEW</h2>
        <div class="glasses">
            <div class="frame"></div>
            <div class="lens left"></div>
            <div class="lens right"></div>
            <div class="beam left" id="beam-left"></div>
            <div class="beam right" id="beam-right"></div>
            <div class="obstacle left" id="obs-left"></div>
            <div class="obstacle right" id="obs-right"></div>
        </div>
    </div>

    <script>
        function getStatus(d) {
            if (d < 0) return ['--', ''];
            if (d < 30) return ['DANGER', 'danger'];
            if (d < 70) return ['WARNING', 'warning'];
            return ['SAFE', 'safe'];
        }

        function getColor(d) {
            if (d < 0) return '#666';
            if (d < 30) return '#ff1744';
            if (d < 70) return '#ffab00';
            return '#00c853';
        }

        setInterval(() => {
            fetch('/data').then(r => r.json()).then(data => {
                // Update numbers
                document.getElementById('left').textContent = data.left < 0 ? '--' : data.left;
                document.getElementById('right').textContent = data.right < 0 ? '--' : data.right;

                const [lt, lc] = getStatus(data.left);
                const [rt, rc] = getStatus(data.right);

                document.getElementById('left-status').textContent = lt;
                document.getElementById('left-status').className = 'status ' + lc;
                document.getElementById('right-status').textContent = rt;
                document.getElementById('right-status').className = 'status ' + rc;

                // Update beams
                const leftColor = getColor(data.left);
                const rightColor = getColor(data.right);
                document.getElementById('beam-left').style.background =
                    `linear-gradient(to bottom, ${leftColor}, transparent)`;
                document.getElementById('beam-right').style.background =
                    `linear-gradient(to bottom, ${rightColor}, transparent)`;

                // Update obstacles
                const leftObs = document.getElementById('obs-left');
                const rightObs = document.getElementById('obs-right');

                if (data.left > 0 && data.left < 200) {
                    leftObs.style.top = (40 + data.left * 0.6) + 'px';
                    leftObs.style.background = leftColor;
                    leftObs.style.color = leftColor;
                    leftObs.style.display = 'block';
                } else {
                    leftObs.style.display = 'none';
                }

                if (data.right > 0 && data.right < 200) {
                    rightObs.style.top = (40 + data.right * 0.6) + 'px';
                    rightObs.style.background = rightColor;
                    rightObs.style.color = rightColor;
                    rightObs.style.display = 'block';
                } else {
                    rightObs.style.display = 'none';
                }
            });
        }, 200);
    </script>
</body>
</html>"""
            self.wfile.write(html.encode())

        elif self.path == '/stream':
            self.send_response(200)
            self.send_header('Content-type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()

            while True:
                with frame_lock:
                    if current_frame is None:
                        time.sleep(0.1)
                        continue
                    frame = current_frame.copy()

                try:
                    _, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                    self.wfile.write(b'--frame\r\n')
                    self.wfile.write(b'Content-Type: image/jpeg\r\n\r\n')
                    self.wfile.write(jpeg.tobytes())
                    self.wfile.write(b'\r\n')
                except:
                    break
                time.sleep(0.066)

        elif self.path == '/data':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(sensor_data).encode())

        elif self.path == '/bluetooth':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            bt_html = """<!DOCTYPE html>
<html>
<head>
    <title>Bluetooth Setup</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: #1a1a2e;
            color: white;
            font-family: 'Segoe UI', Arial, sans-serif;
            padding: 20px;
            min-height: 100vh;
        }
        h1 { color: #00d9ff; margin-bottom: 20px; }
        .status {
            background: #16213e;
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        .connected { border-left: 4px solid #00c853; }
        .disconnected { border-left: 4px solid #ff1744; }
        button {
            background: #00d9ff;
            color: #000;
            border: none;
            padding: 15px 30px;
            border-radius: 10px;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            margin: 10px 5px;
        }
        button:disabled {
            background: #666;
            cursor: not-allowed;
        }
        .devices {
            margin-top: 20px;
        }
        .device {
            background: #16213e;
            padding: 15px;
            border-radius: 10px;
            margin: 10px 0;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .device-name { font-weight: bold; }
        .device-mac { color: #888; font-size: 12px; }
        .pair-btn {
            background: #00c853;
            padding: 10px 20px;
        }
        .spinner {
            display: none;
            margin: 20px auto;
            width: 40px;
            height: 40px;
            border: 4px solid #333;
            border-top: 4px solid #00d9ff;
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        @keyframes spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .back-link {
            display: inline-block;
            margin-bottom: 20px;
            color: #00d9ff;
            text-decoration: none;
        }
        .msg {
            padding: 15px;
            border-radius: 10px;
            margin: 15px 0;
            display: none;
        }
        .msg.success { background: #00c853; display: block; }
        .msg.error { background: #ff1744; display: block; }
    </style>
</head>
<body>
    <a href="/" class="back-link">&larr; Back to Detection</a>
    <h1>Bluetooth Setup</h1>

    <div id="status" class="status disconnected">
        Checking status...
    </div>

    <div id="msg" class="msg"></div>

    <button onclick="scan()" id="scanBtn">Scan for Devices</button>
    <div class="spinner" id="spinner"></div>

    <div class="devices" id="devices"></div>

    <script>
        function checkStatus() {
            fetch('/bt/status')
                .then(r => r.json())
                .then(data => {
                    const el = document.getElementById('status');
                    if (data.connected) {
                        el.className = 'status connected';
                        el.innerHTML = '<strong>Connected:</strong> ' + data.name;
                    } else {
                        el.className = 'status disconnected';
                        el.innerHTML = 'No device connected';
                    }
                });
        }

        function scan() {
            document.getElementById('scanBtn').disabled = true;
            document.getElementById('spinner').style.display = 'block';
            document.getElementById('devices').innerHTML = '';
            document.getElementById('msg').className = 'msg';

            fetch('/bt/scan')
                .then(r => r.json())
                .then(data => {
                    document.getElementById('scanBtn').disabled = false;
                    document.getElementById('spinner').style.display = 'none';

                    const container = document.getElementById('devices');
                    if (data.length === 0) {
                        container.innerHTML = '<p>No devices found. Make sure your earphone is in pairing mode.</p>';
                        return;
                    }

                    container.innerHTML = data.map(d => `
                        <div class="device">
                            <div>
                                <div class="device-name">${d.name}</div>
                                <div class="device-mac">${d.mac}</div>
                            </div>
                            <button class="pair-btn" onclick="pair('${d.mac}')">Pair</button>
                        </div>
                    `).join('');
                })
                .catch(() => {
                    document.getElementById('scanBtn').disabled = false;
                    document.getElementById('spinner').style.display = 'none';
                });
        }

        function pair(mac) {
            document.getElementById('spinner').style.display = 'block';
            document.getElementById('msg').className = 'msg';

            fetch('/bt/pair?mac=' + mac)
                .then(r => r.json())
                .then(data => {
                    document.getElementById('spinner').style.display = 'none';
                    const msg = document.getElementById('msg');
                    if (data.success) {
                        msg.className = 'msg success';
                        msg.textContent = 'Connected successfully!';
                        checkStatus();
                    } else {
                        msg.className = 'msg error';
                        msg.textContent = 'Failed to connect. Try again.';
                    }
                });
        }

        checkStatus();
        setInterval(checkStatus, 5000);
    </script>
</body>
</html>"""
            self.wfile.write(bt_html.encode())

        elif self.path == '/bt/status':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(bt_status()).encode())

        elif self.path == '/bt/scan':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            devices = bt_scan()
            self.wfile.write(json.dumps(devices).encode())

        elif self.path.startswith('/bt/pair'):
            mac = self.path.split('mac=')[1] if 'mac=' in self.path else ''
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            success = bt_pair(mac) if mac else False
            self.wfile.write(json.dumps({'success': success}).encode())

        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True


def get_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip


def main():
    setup_gpio()

    Thread(target=sensor_loop, daemon=True).start()
    Thread(target=camera_loop, daemon=True).start()

    ip = get_ip()
    port = 8080

    print(f"\n{'='*50}")
    print(f"Obstacle Detection")
    print(f"Open: http://{ip}:{port}")
    print(f"{'='*50}\n")

    try:
        server = ThreadingHTTPServer(('0.0.0.0', port), Handler)
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        GPIO.cleanup()


if __name__ == '__main__':
    main()
