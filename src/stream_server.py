"""
Web streaming server for obstacle detection with depth-based spatial awareness.
Detects ANY obstacle (walls, objects, everything) using depth estimation.
"""

import cv2
import time
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from threading import Thread
import socket

from camera import Camera
from depth_detector import DepthDetector
from audio_tts import speak, is_bluetooth_connected


# Global frame storage
current_frame = None
detections_data = {"html": "", "speak": ""}


def draw_depth_zones(frame, obstacles):
    """Draw zone indicators on frame."""
    height, width = frame.shape[:2]

    # Draw zone dividers
    cv2.line(frame, (width//3, 0), (width//3, height), (100, 100, 100), 1)
    cv2.line(frame, (2*width//3, 0), (2*width//3, height), (100, 100, 100), 1)

    # Draw obstacle indicators
    for obs in obstacles:
        # Determine color based on distance
        if obs.distance == "very close":
            color = (0, 0, 255)  # Red
        elif obs.distance == "close":
            color = (0, 165, 255)  # Orange
        elif obs.distance == "nearby":
            color = (0, 255, 255)  # Yellow
        else:
            color = (0, 255, 0)  # Green

        # Determine zone position
        if obs.zone == "left":
            x = width // 6
        elif obs.zone == "right":
            x = 5 * width // 6
        else:
            x = width // 2

        y = height - 50

        # Draw warning indicator
        cv2.circle(frame, (x, y), 30, color, -1)
        cv2.putText(frame, obs.distance[:1].upper(), (x-10, y+8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    return frame


class StreamHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global current_frame

        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            html = """
            <!DOCTYPE html>
            <html>
            <head>
                <title>Obstacle Detection</title>
                <style>
                    body { background: #1a1a1a; color: white; font-family: Arial; text-align: center; margin: 20px; }
                    h1 { color: #4CAF50; }
                    img { max-width: 100%; border: 2px solid #4CAF50; border-radius: 8px; }
                    #detections {
                        margin-top: 20px;
                        padding: 15px;
                        background: #333;
                        border-radius: 8px;
                        font-size: 18px;
                        min-height: 50px;
                    }
                    .close { color: #ff6b6b; }
                    .nearby { color: #ffd93d; }
                    .far { color: #6bcb77; }
                    .legend {
                        margin-top: 10px;
                        font-size: 12px;
                        color: #888;
                    }
                    .legend span { margin: 0 10px; }
                    .status {
                        margin: 10px;
                        padding: 5px 15px;
                        border-radius: 15px;
                        display: inline-block;
                    }
                    .bt-on { background: #4CAF50; }
                    .bt-off { background: #666; }
                </style>
            </head>
            <body>
                <h1>Obstacle Detection</h1>
                <div id="btStatus" class="status bt-off">Checking Bluetooth...</div>
                <br>
                <img src="/stream" alt="Video Stream">
                <div id="detections">Scanning...</div>
                <div class="legend">
                    <span style="color:#ff6b6b">V = Very Close</span>
                    <span style="color:#ffa500">C = Close</span>
                    <span style="color:#ffd93d">N = Nearby</span>
                </div>
                <script>
                    setInterval(() => {
                        fetch('/detections').then(r => r.json()).then(data => {
                            const el = document.getElementById('detections');
                            if (data.html) {
                                el.innerHTML = data.html;
                            } else {
                                el.innerHTML = 'Path clear';
                            }

                            // Update Bluetooth status
                            const btEl = document.getElementById('btStatus');
                            if (data.bluetooth) {
                                btEl.textContent = 'Bluetooth Audio: ON';
                                btEl.className = 'status bt-on';
                            } else {
                                btEl.textContent = 'Bluetooth Audio: OFF';
                                btEl.className = 'status bt-off';
                            }
                        }).catch(() => {
                            document.getElementById('detections').innerHTML = 'Path clear';
                        });
                    }, 300);
                </script>
            </body>
            </html>
            """
            self.wfile.write(html.encode())

        elif self.path == '/stream':
            self.send_response(200)
            self.send_header('Content-type', 'multipart/x-mixed-replace; boundary=frame')
            self.end_headers()

            while True:
                if current_frame is not None:
                    try:
                        _, jpeg = cv2.imencode('.jpg', current_frame, [cv2.IMWRITE_JPEG_QUALITY, 50])
                        self.wfile.write(b'--frame\r\n')
                        self.wfile.write(b'Content-Type: image/jpeg\r\n\r\n')
                        self.wfile.write(jpeg.tobytes())
                        self.wfile.write(b'\r\n')
                    except:
                        break
                time.sleep(0.3)  # ~3 FPS for consistent streaming

        elif self.path == '/detections':
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            import json
            self.wfile.write(json.dumps(detections_data).encode())

    def log_message(self, format, *args):
        pass


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    """Handle requests in separate threads."""
    daemon_threads = True


def detection_loop(depth_model_path: str, camera_id: int = 0):
    global current_frame, detections_data

    camera = Camera(device_id=camera_id, width=320, height=240)
    if not camera.start():
        print("Failed to start camera")
        return

    detector = DepthDetector(model_path=depth_model_path)
    if not detector.load():
        print("Failed to load depth model")
        return

    print("Detection loop started (depth mode)")
    last_speech_time = 0
    speech_cooldown = 2.0
    frame_count = 0
    cached_obstacles = []
    bt_check_interval = 30  # Check Bluetooth every 30 frames
    bt_connected = False

    while True:
        ret, frame = camera.read()
        if not ret or frame is None:
            time.sleep(0.1)
            continue

        frame_count += 1

        # Check Bluetooth status periodically
        if frame_count % bt_check_interval == 0:
            bt_connected = is_bluetooth_connected()

        # Run depth detection every 5 frames (~1 detection per second at 3 FPS)
        if frame_count % 5 == 0:
            cached_obstacles = detector.detect(frame)

        obstacles = cached_obstacles
        current_frame = draw_depth_zones(frame.copy(), obstacles)

        # Build detection data
        current_time = time.time()
        lines = []
        urgent_obstacle = None

        for obs in obstacles:
            # Determine color class
            if obs.distance in ['very close', 'close']:
                css_class = 'close'
                if urgent_obstacle is None:
                    urgent_obstacle = obs
            elif obs.distance == 'nearby':
                css_class = 'nearby'
                if urgent_obstacle is None:
                    urgent_obstacle = obs
            else:
                css_class = 'far'

            announcement = obs.get_announcement()
            lines.append(f'<span class="{css_class}">{announcement}</span>')

        # Speak through Bluetooth if connected
        if urgent_obstacle and (current_time - last_speech_time > speech_cooldown):
            speak_text = urgent_obstacle.get_announcement()
            if speak(speak_text):
                last_speech_time = current_time
                print(f"[SPEAK] {speak_text}")

        detections_data = {
            "html": "<br>".join(lines) if lines else "",
            "speak": "",  # No longer using browser TTS
            "bluetooth": bt_connected
        }

        time.sleep(0.3)  # ~3 FPS for consistent performance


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
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--depth-model', '-d', default='../models/midas_small.tflite')
    parser.add_argument('--camera', '-c', type=int, default=0)
    parser.add_argument('--port', '-p', type=int, default=8080)
    args = parser.parse_args()

    det_thread = Thread(target=detection_loop, args=(args.depth_model, args.camera), daemon=True)
    det_thread.start()

    ip = get_ip()
    print(f"\n{'='*50}")
    print(f"Depth-Based Obstacle Detection")
    print(f"Bluetooth TTS: {'Connected' if is_bluetooth_connected() else 'Searching...'}")
    print(f"Open in browser: http://{ip}:{args.port}")
    print(f"{'='*50}\n")

    server = ThreadingHTTPServer(('0.0.0.0', args.port), StreamHandler)
    server.serve_forever()


if __name__ == '__main__':
    main()
