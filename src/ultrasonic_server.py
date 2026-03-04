"""
Real-time ultrasonic sensor web interface.
Displays LEFT and RIGHT sensor readings with visual indicators.
"""

import RPi.GPIO as GPIO
import time
import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from threading import Thread
import socket

# GPIO pins
LEFT_TRIG = 17
LEFT_ECHO = 27
RIGHT_TRIG = 23
RIGHT_ECHO = 24

# Global sensor data
sensor_data = {"left": -1, "right": -1}


def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(LEFT_TRIG, GPIO.OUT)
    GPIO.setup(LEFT_ECHO, GPIO.IN)
    GPIO.setup(RIGHT_TRIG, GPIO.OUT)
    GPIO.setup(RIGHT_ECHO, GPIO.IN)
    GPIO.output(LEFT_TRIG, False)
    GPIO.output(RIGHT_TRIG, False)


def get_distance(trig, echo):
    """Get distance in cm from ultrasonic sensor."""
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
    """Continuously read sensors."""
    global sensor_data
    while True:
        left = get_distance(LEFT_TRIG, LEFT_ECHO)
        right = get_distance(RIGHT_TRIG, RIGHT_ECHO)
        sensor_data = {"left": left, "right": right}
        time.sleep(0.1)  # 10 readings per second


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            html = """<!DOCTYPE html>
<html>
<head>
    <title>Ultrasonic Sensors</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            background: #1a1a2e;
            color: white;
            font-family: 'Segoe UI', Arial, sans-serif;
            min-height: 100vh;
            display: flex;
            flex-direction: column;
            align-items: center;
            padding: 20px;
        }
        h1 {
            color: #00d9ff;
            margin-bottom: 30px;
            font-size: 24px;
        }
        .container {
            display: flex;
            gap: 40px;
            justify-content: center;
            flex-wrap: wrap;
        }
        .sensor {
            background: #16213e;
            border-radius: 20px;
            padding: 30px;
            text-align: center;
            width: 200px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
        }
        .sensor h2 {
            font-size: 18px;
            margin-bottom: 20px;
            color: #888;
        }
        .distance {
            font-size: 48px;
            font-weight: bold;
            margin-bottom: 10px;
        }
        .unit {
            font-size: 16px;
            color: #666;
        }
        .bar-container {
            width: 100%;
            height: 20px;
            background: #0f0f23;
            border-radius: 10px;
            margin-top: 20px;
            overflow: hidden;
        }
        .bar {
            height: 100%;
            border-radius: 10px;
            transition: width 0.1s, background 0.1s;
        }
        .status {
            margin-top: 15px;
            padding: 8px 16px;
            border-radius: 20px;
            font-size: 14px;
            font-weight: bold;
        }
        .safe { background: #00c853; color: #000; }
        .warning { background: #ffab00; color: #000; }
        .danger { background: #ff1744; color: #fff; }
        .error { background: #666; color: #fff; }

        .top-view {
            margin-top: 40px;
            background: #16213e;
            border-radius: 20px;
            padding: 30px;
            text-align: center;
        }
        .top-view h2 {
            color: #888;
            margin-bottom: 20px;
        }
        .glasses {
            position: relative;
            width: 300px;
            height: 100px;
            margin: 0 auto;
        }
        .frame {
            position: absolute;
            top: 30px;
            left: 50px;
            width: 200px;
            height: 40px;
            border: 3px solid #444;
            border-radius: 20px;
        }
        .lens {
            position: absolute;
            top: 35px;
            width: 80px;
            height: 30px;
            background: rgba(0,217,255,0.1);
            border: 2px solid #00d9ff;
            border-radius: 15px;
        }
        .lens.left { left: 60px; }
        .lens.right { left: 160px; }
        .beam {
            position: absolute;
            top: 50px;
            width: 4px;
            height: 150px;
            transform-origin: top center;
            opacity: 0.7;
        }
        .beam.left {
            left: 100px;
            transform: rotate(-30deg);
        }
        .beam.right {
            left: 200px;
            transform: rotate(30deg);
        }
        .obstacle {
            position: absolute;
            width: 20px;
            height: 20px;
            border-radius: 50%;
            transform: translate(-50%, -50%);
        }
        .obstacle.left { left: 50px; }
        .obstacle.right { left: 250px; }
    </style>
</head>
<body>
    <h1>Ultrasonic Obstacle Detection</h1>

    <div class="container">
        <div class="sensor">
            <h2>LEFT SENSOR</h2>
            <div class="distance" id="left-dist">--</div>
            <div class="unit">cm</div>
            <div class="bar-container">
                <div class="bar" id="left-bar"></div>
            </div>
            <div class="status" id="left-status">--</div>
        </div>

        <div class="sensor">
            <h2>RIGHT SENSOR</h2>
            <div class="distance" id="right-dist">--</div>
            <div class="unit">cm</div>
            <div class="bar-container">
                <div class="bar" id="right-bar"></div>
            </div>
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
        function getColor(dist) {
            if (dist < 0) return '#666';
            if (dist < 30) return '#ff1744';
            if (dist < 70) return '#ffab00';
            return '#00c853';
        }

        function getStatus(dist) {
            if (dist < 0) return ['ERROR', 'error'];
            if (dist < 30) return ['DANGER', 'danger'];
            if (dist < 70) return ['WARNING', 'warning'];
            return ['SAFE', 'safe'];
        }

        function update() {
            fetch('/data')
                .then(r => r.json())
                .then(data => {
                    // Left sensor
                    const left = data.left;
                    document.getElementById('left-dist').textContent = left < 0 ? '--' : left;
                    const leftBar = document.getElementById('left-bar');
                    const leftPct = left < 0 ? 0 : Math.max(0, Math.min(100, (200 - left) / 2));
                    leftBar.style.width = leftPct + '%';
                    leftBar.style.background = getColor(left);
                    const [leftText, leftClass] = getStatus(left);
                    const leftStatus = document.getElementById('left-status');
                    leftStatus.textContent = leftText;
                    leftStatus.className = 'status ' + leftClass;

                    // Right sensor
                    const right = data.right;
                    document.getElementById('right-dist').textContent = right < 0 ? '--' : right;
                    const rightBar = document.getElementById('right-bar');
                    const rightPct = right < 0 ? 0 : Math.max(0, Math.min(100, (200 - right) / 2));
                    rightBar.style.width = rightPct + '%';
                    rightBar.style.background = getColor(right);
                    const [rightText, rightClass] = getStatus(right);
                    const rightStatus = document.getElementById('right-status');
                    rightStatus.textContent = rightText;
                    rightStatus.className = 'status ' + rightClass;

                    // Top view beams
                    document.getElementById('beam-left').style.background =
                        `linear-gradient(to bottom, ${getColor(left)}, transparent)`;
                    document.getElementById('beam-right').style.background =
                        `linear-gradient(to bottom, ${getColor(right)}, transparent)`;

                    // Obstacles
                    const leftObs = document.getElementById('obs-left');
                    const rightObs = document.getElementById('obs-right');
                    if (left > 0 && left < 200) {
                        leftObs.style.top = (50 + left * 0.7) + 'px';
                        leftObs.style.background = getColor(left);
                        leftObs.style.display = 'block';
                    } else {
                        leftObs.style.display = 'none';
                    }
                    if (right > 0 && right < 200) {
                        rightObs.style.top = (50 + right * 0.7) + 'px';
                        rightObs.style.background = getColor(right);
                        rightObs.style.display = 'block';
                    } else {
                        rightObs.style.display = 'none';
                    }
                })
                .catch(err => console.error(err));
        }

        setInterval(update, 100);
        update();
    </script>
</body>
</html>"""
            self.wfile.write(html.encode())

        elif self.path == '/data':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            self.wfile.write(json.dumps(sensor_data).encode())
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

    # Start sensor reading thread
    sensor_thread = Thread(target=sensor_loop, daemon=True)
    sensor_thread.start()

    ip = get_ip()
    port = 8080

    print(f"\n{'='*50}")
    print(f"Ultrasonic Sensor Monitor")
    print(f"Open in browser: http://{ip}:{port}")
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
