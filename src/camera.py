"""
Camera capture module for USB camera on Raspberry Pi 4.
With auto-reconnect for unstable USB cameras.
"""

import cv2
import numpy as np
import time


class Camera:
    def __init__(self, device_id: int = 0, width: int = 320, height: int = 240):
        """
        Initialize USB camera.

        Args:
            device_id: USB camera device index (usually 0 for first camera)
            width: Frame width (lower = more stable)
            height: Frame height
        """
        self.device_id = device_id
        self.width = width
        self.height = height
        self.cap = None
        self.last_frame = None
        self.fail_count = 0
        self.max_fails = 5

    def start(self) -> bool:
        """Start camera capture. Returns True if successful."""
        return self._open_camera()

    def _open_camera(self) -> bool:
        """Open or reopen the camera."""
        if self.cap is not None:
            self.cap.release()
            time.sleep(0.5)

        # Force V4L2 backend to avoid GStreamer issues on Pi
        self.cap = cv2.VideoCapture(self.device_id, cv2.CAP_V4L2)

        if not self.cap.isOpened():
            # Try with device path if index fails
            self.cap = cv2.VideoCapture(f'/dev/video{self.device_id}', cv2.CAP_V4L2)

        if not self.cap.isOpened():
            print(f"Error: Could not open camera {self.device_id}")
            return False

        # Use MJPEG format for better compatibility
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        # Use lower resolution and framerate for stability
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, 15)  # Lower FPS
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        print(f"Camera started: {self.width}x{self.height} @ 15fps (V4L2)")
        self.fail_count = 0
        return True

    def read(self) -> tuple[bool, np.ndarray | None]:
        """Read a frame from the camera with auto-reconnect."""
        if self.cap is None:
            if not self._open_camera():
                return False, self.last_frame

        ret, frame = self.cap.read()

        if not ret:
            self.fail_count += 1
            print(f"Frame read failed ({self.fail_count}/{self.max_fails})")

            if self.fail_count >= self.max_fails:
                print("Too many failures, reconnecting camera...")
                time.sleep(1)
                self._open_camera()

            return False, self.last_frame

        self.fail_count = 0
        self.last_frame = frame
        return True, frame

    def stop(self):
        """Release camera resources."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
            print("Camera stopped")


def list_cameras(max_devices: int = 5) -> list[int]:
    """List available camera device IDs."""
    available = []
    for i in range(max_devices):
        cap = cv2.VideoCapture(i, cv2.CAP_V4L2)
        if cap.isOpened():
            available.append(i)
            cap.release()
    return available


if __name__ == "__main__":
    print("Available cameras:", list_cameras())

    cam = Camera()
    if cam.start():
        print("Press 'q' to quit")
        while True:
            ret, frame = cam.read()
            if frame is not None:
                cv2.imshow("Camera Test", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cam.stop()
        cv2.destroyAllWindows()
