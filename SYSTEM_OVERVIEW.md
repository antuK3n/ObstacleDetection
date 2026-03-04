# Obstacle Detection System - Technical Overview

## Introduction

This wearable obstacle detection system is designed to assist visually impaired users in navigating their environment safely. The system combines **ultrasonic ranging** with **camera-based contrast analysis** to provide real-time spatial awareness through audio feedback.

---

## System Architecture

### Hardware Components

| Component | Purpose |
|-----------|---------|
| Raspberry Pi 4 | Central processing unit |
| 2x HC-SR04+ Ultrasonic Sensors | Primary distance measurement |
| USB Camera | Visual contrast analysis |
| Bluetooth Earphone | Audio alert delivery |

### Sensor Placement

The system uses a dual-sensor configuration mounted on eyewear frames:

- **Left Sensor**: Mounted on the left side of the frame, facing forward
- **Right Sensor**: Mounted on the right side of the frame, facing forward

Both sensors point straight ahead, with their lateral separation providing spatial differentiation. When an obstacle is closer to the left sensor, it registers a shorter distance on that side, and vice versa. This allows the system to determine obstacle direction without requiring angled sensors.

---

## Detection Methodology

### Primary Detection: Ultrasonic Ranging

The HC-SR04+ sensors emit 40kHz ultrasonic pulses and measure the time-of-flight to calculate distance:

```
Distance (cm) = (Echo Time × Speed of Sound) / 2
```

**Sampling Rate**: 10 readings per second per sensor

**Effective Range**: 2cm - 400cm

### Secondary Detection: Camera Contrast Analysis

The camera module performs real-time **edge contrast analysis** to supplement ultrasonic readings. This addresses a key limitation of ultrasonic sensors: their inability to detect soft or sound-absorbing materials (fabric, foam, certain foliage).

**How it works:**

1. The camera captures frames at 5 FPS
2. Each frame undergoes Sobel edge detection to identify high-contrast boundaries
3. Edge density in the left and right regions of the frame is calculated
4. Sudden increases in edge density (>40% change between frames) indicate approaching obstacles

This contrast-based approach provides:
- Detection of thin obstacles (poles, wires) that ultrasonic waves may miss
- Validation of ultrasonic readings through visual confirmation
- Early warning for obstacles entering the peripheral field of view

**Sensor Fusion**: When both ultrasonic and contrast detection agree on obstacle presence, confidence is high. When they disagree, the system defaults to the more cautious reading (closer distance).

---

## Alert System

### Distance Thresholds

| Zone | Distance | Alert Type |
|------|----------|------------|
| Danger | 0 - 70 cm | "Obstacle [direction]" |
| Caution | 70 - 140 cm | "Caution [direction]" |
| Safe | > 140 cm | No alert |

### Direction Logic

The system determines obstacle direction based on sensor readings:

- **Left**: Left sensor detects closer obstacle
- **Right**: Right sensor detects closer obstacle
- **Ahead**: Both sensors detect obstacles at similar distances (within 20cm)

### Audio Delivery

- Pre-recorded WAV files for natural voice quality
- Delivered via Bluetooth to minimize cable interference
- 4-second cooldown between alerts to prevent audio fatigue

---

## Web Interface (Debug)

The system hosts a local web server (port 8080) primarily for development and debugging purposes:

- **Live Camera Feed**: Real-time video stream for verifying camera alignment and contrast detection
- **Sensor Dashboard**: Visual representation of left/right distances with color-coded status indicators
- **Top-View Diagram**: Bird's-eye visualization of detected obstacles relative to the user

This interface allows developers to monitor sensor readings, verify detection accuracy, and troubleshoot issues without requiring physical access to the device.

Access via: `http://[device-ip]:8080`

---

## Code Architecture

### Main Server (`natatae_server.py`)

The system runs as a single Python process with multiple concurrent threads:

```
Main Thread
├── HTTP Server (ThreadingHTTPServer)
│   ├── GET /        → Web interface
│   ├── GET /data    → JSON sensor readings
│   └── GET /video   → MJPEG camera stream
│
├── Sensor Thread (sensor_loop)
│   └── Polls ultrasonic sensors at 10Hz
│
├── Camera Thread (camera_loop)
│   └── Captures frames at 5 FPS, performs edge analysis
│
└── Audio Thread (spawned per alert)
    └── Plays WAV via PulseAudio → Bluetooth
```

### Ultrasonic Reading Implementation

```python
def get_distance(trig, echo):
    # Send 10μs trigger pulse
    GPIO.output(trig, True)
    time.sleep(0.00001)
    GPIO.output(trig, False)

    # Measure echo pulse duration
    while GPIO.input(echo) == 0:
        pulse_start = time.time()
    while GPIO.input(echo) == 1:
        pulse_end = time.time()

    # Calculate distance (speed of sound = 343m/s)
    distance = (pulse_end - pulse_start) * 17150
    return round(distance, 1)
```

### Edge Contrast Detection Implementation

The camera thread performs Sobel edge detection to identify obstacles that ultrasonic sensors might miss:

```python
def analyze_frame(frame):
    # Convert to grayscale
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # Apply Sobel edge detection
    sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
    edges = np.sqrt(sobel_x**2 + sobel_y**2)

    # Split frame into left/right regions
    height, width = edges.shape
    left_region = edges[:, :width//2]
    right_region = edges[:, width//2:]

    # Calculate edge density per region
    left_density = np.mean(left_region)
    right_density = np.mean(right_region)

    return left_density, right_density
```

When edge density spikes (>40% increase from previous frame), it indicates an obstacle entering the field of view. This data supplements ultrasonic readings for more reliable detection.

### Alert Logic

The sensor loop evaluates both sensors and triggers appropriate alerts:

```python
# Determine alert based on which sensor is closer
if left_danger and right_danger:
    if abs(left - right) < 20:  # Similar distance = ahead
        play_alert("obstacle ahead")
    elif left < right:
        play_alert("obstacle left")
    else:
        play_alert("obstacle right")
elif left_danger:
    play_alert("obstacle left")
elif right_danger:
    play_alert("obstacle right")
```

### Audio Playback

Alerts use pre-recorded WAV files played through PulseAudio to the Bluetooth sink:

```python
def play_alert(alert_name):
    global last_alert_time

    # Enforce cooldown to prevent spam
    if time.time() - last_alert_time < ALERT_COOLDOWN:
        return False

    last_alert_time = time.time()

    # Play asynchronously via PulseAudio
    def _play():
        subprocess.run(['paplay', SOUNDS[alert_name]],
                      stdout=subprocess.DEVNULL,
                      stderr=subprocess.DEVNULL)

    Thread(target=_play, daemon=True).start()
    return True
```

### Web Interface

The HTTP handler serves:
- **`/`** - Full HTML/CSS/JS dashboard with real-time updates
- **`/data`** - JSON endpoint returning `{"left": float, "right": float}`
- **`/video`** - MJPEG stream using multipart content boundaries

```python
# MJPEG streaming implementation
self.send_header('Content-type', 'multipart/x-mixed-replace; boundary=--frame')
while True:
    _, jpeg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
    self.wfile.write(b'--frame\r\n')
    self.wfile.write(b'Content-Type: image/jpeg\r\n\r\n')
    self.wfile.write(jpeg.tobytes())
```

---

## Auto-Start Behavior

The system is configured to start automatically on boot:

1. Raspberry Pi powers on
2. Bluetooth auto-connects to paired earphone
3. Obstacle detection service starts after 30-second delay (allows Bluetooth to initialize)
4. Audio alerts begin immediately upon obstacle detection

No manual intervention required for normal operation.

---

## Technical Specifications

| Parameter | Value |
|-----------|-------|
| Detection Range | 2 - 400 cm |
| Sensor Beam Angle | ~30° per sensor |
| Update Rate | 10 Hz |
| Alert Cooldown | 4 seconds |
| Power Source | USB-C (5V/3A) |
| Connectivity | WiFi + Bluetooth |

---

## Limitations

- Ultrasonic sensors may not detect soft/absorbing materials reliably
- Glass surfaces can cause false readings due to specular reflection
- Heavy rain may interfere with ultrasonic propagation
- Bluetooth audio has ~100ms latency

---
