# Obstacle Detection Accessibility Aid

user pass
pi
obstaclepi

Converge_5GHz_2ZbxYc

## Project Overview

A wearable obstacle detection system designed as an accessibility aid for visually impaired users.

### Concept
- Camera mounted on **sunglasses**
- Raspberry Pi 4 in **pocket**
- **Bluetooth earphones** for text-to-speech audio feedback
- Real-time object detection with spoken alerts

---

## Hardware Components

### Raspberry Pi 4
- **Status**: Already available (from previous research group)
- **Condition**: Equipped with heatsinks
- **Key Features**:
  - Bluetooth 5.0 (for audio output to earphones)
  - Sufficient compute power for lightweight ML models
  - Multiple USB ports for camera connection

### Camera Module

#### Original CSI Camera (Not Recommended for This Project)
The stock Raspberry Pi camera uses a **ribbon cable (FFC - Flat Flexible Cable)**:
- 15-pin connector
- Connects to the CSI (Camera Serial Interface) port
- **Problems for wearable use**:
  - Too short (~15cm)
  - Too rigid for routing through clothing
  -  Clothing routing

#### Recommended: USB Camera

For a sunglasses-to-pocket setup, a USB camera is more practical.

**Why USB over CSI for wearables**:
- Much more flexible cable
- Easier routing (glasses → behind ear → down to pocket)
- Longer cable options (up to 3m+)
- Slightly higher latency than CSI, but acceptable for this use case

---

## Camera Recommendations

### Top Pick: Arducam 2MP Low Light USB Camera
- **Size**: 19.5 x 15 x 17.3 mm (very small)
- **Resolution**: 1080p
- **Connector**: USB-C with adapter included
- **Pros**:
  - Low-light performance (important for indoor use)
  - Metal housing for durability
  - UVC compliant (plug-and-play, no drivers)
- **Price**: ~$30-40
- **Link**: https://www.arducam.com/product/arducam-2mp-low-light-usb-camera-module-with-m12-pinhole-lens/

### Budget Option: ELP 720P Super Mini USB Camera
- **Resolution**: 720p @ 30fps
- **Cable**: ~1m included
- **Pros**: Cheap (~$15-20), no drivers needed
- **Cons**: Basic image quality
- **Link**: https://www.amazon.com/ELP-megapixel-Camera-Module-45degree/dp/B01DRJX8JU

### Camera Selection Criteria

| Feature | Recommendation |
|---------|----------------|
| Resolution | 720p or 1080p (4K strains the Pi) |
| Field of View | Wide angle 90°+ (capture more environment) |
| Driver | UVC compliant (plug-and-play) |
| Cable | Long and flexible |
| Form Factor | Small for glasses mounting |

---

## Physical Setup Concept

```
    [Sunglasses]
         |
    [USB Camera] ← mounted on frame/temple
         |
    (flexible USB cable routed behind ear, under collar)
         |
    [Raspberry Pi 4] ← in pocket or belt pouch
         |
    (Bluetooth 5.0)
         |
    [Bluetooth Earphones] ← audio output for TTS
```

### Mounting Ideas for Camera on Glasses
- 3D print a custom clip/housing
- Strong adhesive or mounting tape
- Attach to temple (arm) near the hinge
- Or clip to the bridge between lenses

---

## Software Components

### Project Structure

```
ObstacleDetection/
├── PROJECT_PLAN.md          # This file
├── requirements.txt         # Python dependencies
├── download_model.py        # Script to download ML model
├── models/                  # TFLite models (after download)
│   └── ssd_mobilenet_v1.tflite
└── src/
    ├── __init__.py
    ├── camera.py            # USB camera capture module
    ├── detector.py          # Object detection with TFLite
    └── main.py              # Main application entry point
```

### Setup Instructions (on Raspberry Pi 4)

```bash
# 1. Clone or copy the project
cd ~/ObstacleDetection

# 2. Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Download the ML model
python download_model.py

# 5. Test camera (optional)
python src/camera.py

# 6. Run obstacle detection
cd src
python main.py

# For headless mode (no display):
python main.py --headless
```

### Command Line Options

```
python main.py [OPTIONS]

  --model, -m     Path to TFLite model (default: models/ssd_mobilenet_v1.tflite)
  --camera, -c    Camera device ID (default: 0)
  --headless      Run without display output
```

---

### Development Progress

#### Phase 1: Basic Setup
- [x] Camera feed capture module (`src/camera.py`)
- [x] Test USB camera compatibility
- [ ] Basic video stream verification (needs hardware)

#### Phase 2: Object Detection
- [x] Choose ML model → MobileNet SSD (TensorFlow Lite)
- [x] Implement real-time object detection (`src/detector.py`)
- [x] Main application loop (`src/main.py`)
- [ ] Test and optimize on Pi 4 (needs hardware)

#### Phase 3: Audio Output (TODO)
- [ ] Bluetooth audio pairing
- [ ] Text-to-speech integration
- [ ] Spoken alerts for detected obstacles

#### Phase 4: Refinement (TODO)
- [x] Detection filtering (cooldown to avoid repetitive alerts)
- [ ] Distance estimation (if possible)
- [ ] Battery/power management considerations

---

## Detected Objects

The system detects these obstacle-relevant objects:
- **People & Animals**: person, dog, cat
- **Vehicles**: bicycle, car, motorcycle, bus, truck
- **Furniture**: chair, couch, bed, dining table
- **Street Objects**: stop sign, fire hydrant, bench
- **Other**: potted plant, tv, suitcase, backpack, toilet

---

## Notes

- Text-to-speech implementation will be done later
- Focus first on getting camera + detection working
- Pi 4 Bluetooth will handle audio output to earphones
- Model used: MobileNet SSD v1 (quantized, optimized for edge devices)

---

## Resources

- Arducam USB Cameras: https://blog.arducam.com/usb-board-cameras-uvc-modules-webcams/
- Raspberry Pi Camera Documentation: https://www.raspberrypi.com/documentation/accessories/camera.html
- TensorFlow Lite Object Detection: https://www.tensorflow.org/lite/examples/object_detection/overview
