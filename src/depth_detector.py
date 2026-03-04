"""
Depth-based obstacle detection using MiDaS.
Detects obstacles (walls, objects, anything) based on depth estimation.
Uses OpenCV DNN for inference (compatible with Python 3.13+).
"""

import numpy as np
import cv2


class DepthObstacle:
    """Represents an obstacle detected by depth."""

    def __init__(self, zone: str, distance: str, depth_value: float):
        self.zone = zone  # "left", "center", "right"
        self.distance = distance  # "very close", "close", "nearby", "far"
        self.depth_value = depth_value

        # Map zone to position phrase
        if zone == "left":
            self.position = "on your left"
        elif zone == "right":
            self.position = "on your right"
        else:
            self.position = "ahead"

    def get_announcement(self) -> str:
        return f"obstacle {self.distance}, {self.position}"

    def __repr__(self):
        return f"DepthObstacle({self.zone}, {self.distance})"


class DepthDetector:
    """Depth-based obstacle detection using MiDaS model with OpenCV DNN."""

    def __init__(self, model_path: str):
        self.model_path = model_path
        self.net = None
        self.input_shape = (256, 256)  # MiDaS small input size

        # Thresholds for distance estimation (tuned for MiDaS ONNX output)
        # MiDaS outputs inverse depth: higher value = closer
        # Higher thresholds = less sensitive, only alerts for very close objects
        self.very_close_threshold = 0.98  # Only top 2% - really close!
        self.close_threshold = 0.95       # Top 5%
        self.nearby_threshold = 0.90      # Top 10%

    def load(self) -> bool:
        """Load the MiDaS ONNX model using OpenCV DNN."""
        try:
            # Convert .tflite path to .onnx if needed
            if self.model_path.endswith('.tflite'):
                self.model_path = self.model_path.replace('.tflite', '.onnx')

            self.net = cv2.dnn.readNetFromONNX(self.model_path)
            self.net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
            self.net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)

            print(f"Depth model loaded: {self.model_path}")
            print(f"Depth input shape: {self.input_shape}")
            return True
        except Exception as e:
            print(f"Error loading depth model: {e}")
            return False

    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Preprocess frame for MiDaS input."""
        # Resize to model input size
        resized = cv2.resize(frame, self.input_shape)

        # Convert BGR to RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        # Normalize to [0, 1] and convert to float32
        normalized = rgb.astype(np.float32) / 255.0

        # Transpose from HWC to CHW format for ONNX
        transposed = np.transpose(normalized, (2, 0, 1))

        # Add batch dimension
        input_data = np.expand_dims(transposed, axis=0)

        return input_data

    def get_depth_map(self, frame: np.ndarray) -> tuple:
        """Get depth map from frame. Returns (normalized_depth, raw_max)."""
        if self.net is None:
            return None, 0

        input_data = self.preprocess(frame)
        self.net.setInput(input_data)
        depth = self.net.forward()

        # Squeeze any extra dimensions to get 2D depth map
        depth = np.squeeze(depth)

        # Ensure it's 2D
        if len(depth.shape) > 2:
            depth = depth[:, :, 0]

        # Store raw max for absolute distance check
        raw_max = depth.max()

        # Normalize depth to 0-1 range
        depth_min = depth.min()
        depth_max = depth.max()
        if depth_max - depth_min > 0:
            depth_normalized = (depth - depth_min) / (depth_max - depth_min)
        else:
            depth_normalized = np.zeros_like(depth)

        return depth_normalized, raw_max

    def _get_distance_label(self, depth_value: float) -> str:
        """Convert normalized depth value to distance label."""
        if depth_value >= self.very_close_threshold:
            return "very close"
        elif depth_value >= self.close_threshold:
            return "close"
        elif depth_value >= self.nearby_threshold:
            return "nearby"
        else:
            return "far"

    def detect(self, frame: np.ndarray) -> list:
        """Detect obstacles in left, center, right zones."""
        result = self.get_depth_map(frame)
        if result[0] is None:
            return []

        depth_map, raw_max = result

        # Absolute threshold: if raw max depth is too low, nothing is close
        # MiDaS small ONNX outputs ~5-15 for far objects, ~20-50+ for close
        # Only alert if something is actually close (raw value > 15)
        if raw_max < 15:
            return []  # Nothing close enough to worry about

        height, width = depth_map.shape

        # Focus on lower 2/3 of frame (where obstacles matter)
        y_start = height // 3

        # Three zones - but ignore far edges (10% each side)
        edge = width // 10
        zone_width = (width - 2 * edge) // 3

        zones = {
            "left": depth_map[y_start:, edge:edge + zone_width],
            "center": depth_map[y_start:, edge + zone_width:edge + 2*zone_width],
            "right": depth_map[y_start:, edge + 2*zone_width:width - edge]
        }

        obstacles = []

        for zone_name, zone_depth in zones.items():
            max_depth = zone_depth.max()

            if max_depth >= self.nearby_threshold:
                distance = self._get_distance_label(max_depth)
                obstacle = DepthObstacle(zone_name, distance, max_depth)
                obstacles.append(obstacle)

        # Sort by depth (closest first)
        obstacles.sort(key=lambda x: x.depth_value, reverse=True)

        return obstacles

    def get_visualization(self, frame: np.ndarray, depth_map: np.ndarray = None) -> np.ndarray:
        """Create a visualization of the depth map overlaid on frame."""
        if depth_map is None:
            result = self.get_depth_map(frame)
            depth_map = result[0] if result[0] is not None else None

        if depth_map is None:
            return frame

        # Resize depth map to frame size
        h, w = frame.shape[:2]
        depth_resized = cv2.resize(depth_map, (w, h))

        # Convert to colormap (red = close, blue = far)
        depth_colored = cv2.applyColorMap(
            (depth_resized * 255).astype(np.uint8),
            cv2.COLORMAP_JET
        )

        # Blend with original frame
        blended = cv2.addWeighted(frame, 0.6, depth_colored, 0.4, 0)

        return blended
