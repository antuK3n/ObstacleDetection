"""
Main application for obstacle detection accessibility aid.
"""

import cv2
import time
import argparse
from pathlib import Path

from camera import Camera
from detector import ObstacleDetector, OBSTACLE_LABELS


def draw_detections(frame, detections):
    """Draw bounding boxes and labels on frame."""
    height, width = frame.shape[:2]

    for det in detections:
        # Convert normalized bbox to pixel coordinates
        y_min, x_min, y_max, x_max = det.bbox
        x1 = int(x_min * width)
        y1 = int(y_min * height)
        x2 = int(x_max * width)
        y2 = int(y_max * height)

        # Draw box
        color = (0, 255, 0)  # Green
        cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

        # Draw label
        label = f"{det.label}: {det.confidence:.2f}"
        cv2.putText(frame, label, (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    return frame


def run_detection(model_path: str, camera_id: int = 0, show_display: bool = True):
    """
    Run the obstacle detection loop.

    Args:
        model_path: Path to TFLite model
        camera_id: Camera device ID
        show_display: Whether to show visual output (disable on headless Pi)
    """
    # Initialize camera
    camera = Camera(device_id=camera_id, width=640, height=480)
    if not camera.start():
        print("Failed to start camera. Exiting.")
        return

    # Initialize detector
    detector = ObstacleDetector(model_path=model_path, confidence_threshold=0.5)
    if not detector.load():
        print("Failed to load model. Exiting.")
        camera.stop()
        return

    print("\n" + "=" * 50)
    print("Obstacle Detection Running")
    print("=" * 50)
    print(f"Detecting: {', '.join(sorted(OBSTACLE_LABELS))}")
    print("Press 'q' to quit (if display enabled)")
    print("=" * 50 + "\n")

    frame_count = 0
    start_time = time.time()
    last_detection_time = 0
    detection_cooldown = 1.0  # Seconds between announcing same object

    # Track recent detections to avoid spam
    recent_detections = {}

    try:
        while True:
            ret, frame = camera.read()
            if not ret:
                print("Failed to read frame")
                break

            # Run detection
            detections = detector.detect(frame)

            # Process detections
            current_time = time.time()
            for det in detections:
                last_seen = recent_detections.get(det.label, 0)
                if current_time - last_seen > detection_cooldown:
                    # New detection or cooldown passed
                    print(f"[DETECTED] {det.label} (confidence: {det.confidence:.2f})")
                    recent_detections[det.label] = current_time
                    # TODO: Add TTS announcement here

            # Show display if enabled
            if show_display:
                display_frame = draw_detections(frame.copy(), detections)

                # Show FPS
                frame_count += 1
                elapsed = time.time() - start_time
                fps = frame_count / elapsed if elapsed > 0 else 0
                cv2.putText(display_frame, f"FPS: {fps:.1f}", (10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                cv2.imshow("Obstacle Detection", display_frame)
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break

    except KeyboardInterrupt:
        print("\nStopping...")

    finally:
        camera.stop()
        if show_display:
            cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description="Obstacle Detection Accessibility Aid")
    parser.add_argument(
        "--model", "-m",
        type=str,
        default="models/ssd_mobilenet_v1.tflite",
        help="Path to TFLite model file"
    )
    parser.add_argument(
        "--camera", "-c",
        type=int,
        default=0,
        help="Camera device ID"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without display (for headless Pi)"
    )

    args = parser.parse_args()

    # Check model exists
    if not Path(args.model).exists():
        print(f"Model not found: {args.model}")
        print("Run 'python download_model.py' to download the model first.")
        return

    run_detection(
        model_path=args.model,
        camera_id=args.camera,
        show_display=not args.headless
    )


if __name__ == "__main__":
    main()
