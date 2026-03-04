"""
Object detection module using TensorFlow Lite.
Optimized for Raspberry Pi 4 with spatial awareness.
"""

import numpy as np

try:
    from tflite_runtime.interpreter import Interpreter
except ImportError:
    import tensorflow as tf
    Interpreter = tf.lite.Interpreter


# COCO dataset labels
COCO_LABELS = {
    0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 4: 'airplane',
    5: 'bus', 6: 'train', 7: 'truck', 8: 'boat', 9: 'traffic light',
    10: 'fire hydrant', 12: 'stop sign', 13: 'parking meter', 14: 'bench',
    15: 'bird', 16: 'cat', 17: 'dog', 18: 'horse', 19: 'sheep',
    20: 'cow', 21: 'elephant', 22: 'bear', 23: 'zebra', 24: 'giraffe',
    26: 'backpack', 27: 'umbrella', 30: 'handbag', 31: 'tie', 32: 'suitcase',
    33: 'frisbee', 34: 'skis', 35: 'snowboard', 36: 'sports ball', 37: 'kite',
    38: 'baseball bat', 39: 'baseball glove', 40: 'skateboard', 41: 'surfboard',
    42: 'tennis racket', 43: 'bottle', 45: 'wine glass', 46: 'cup',
    47: 'fork', 48: 'knife', 49: 'spoon', 50: 'bowl', 51: 'banana',
    52: 'apple', 53: 'sandwich', 54: 'orange', 55: 'broccoli', 56: 'carrot',
    57: 'hot dog', 58: 'pizza', 59: 'donut', 60: 'cake', 61: 'chair',
    62: 'couch', 63: 'potted plant', 64: 'bed', 66: 'dining table',
    69: 'toilet', 71: 'tv', 72: 'laptop', 73: 'mouse', 74: 'remote',
    75: 'keyboard', 76: 'cell phone', 77: 'microwave', 78: 'oven',
    79: 'toaster', 80: 'sink', 81: 'refrigerator', 83: 'book', 84: 'clock',
    85: 'vase', 86: 'scissors', 87: 'teddy bear', 88: 'hair drier', 89: 'toothbrush'
}

# Objects relevant for navigation
OBSTACLE_LABELS = {
    'person', 'bicycle', 'car', 'motorcycle', 'bus', 'truck', 'dog', 'cat',
    'chair', 'couch', 'potted plant', 'dining table', 'bed', 'toilet',
    'tv', 'stop sign', 'fire hydrant', 'bench', 'suitcase', 'backpack'
}


class Detection:
    """Represents a detected object with spatial info."""

    def __init__(self, label: str, confidence: float, bbox: tuple):
        self.label = label
        self.confidence = confidence
        self.bbox = bbox  # (y_min, x_min, y_max, x_max) normalized 0-1

        # Calculate spatial properties
        y_min, x_min, y_max, x_max = bbox
        self.center_x = (x_min + x_max) / 2
        self.center_y = (y_min + y_max) / 2
        self.width = x_max - x_min
        self.height = y_max - y_min
        self.area = self.width * self.height

        # Determine position (left/center/right)
        self.position = self._get_position()

        # Estimate distance based on size
        self.distance = self._estimate_distance()

    def _get_position(self) -> str:
        """Determine if object is left, center, or right."""
        if self.center_x < 0.33:
            return "on your left"
        elif self.center_x > 0.67:
            return "on your right"
        else:
            return "ahead"

    def _estimate_distance(self) -> str:
        """Estimate distance based on bounding box size."""
        # Larger area = closer object
        # These thresholds are approximate and may need tuning
        if self.area > 0.25:  # Takes up >25% of frame
            return "very close"
        elif self.area > 0.10:  # >10% of frame
            return "close"
        elif self.area > 0.03:  # >3% of frame
            return "nearby"
        else:
            return "far"

    def get_announcement(self) -> str:
        """Get spoken announcement for this detection."""
        return f"{self.label} {self.distance}, {self.position}"

    def __repr__(self):
        return f"Detection({self.label}, {self.position}, {self.distance})"


class ObstacleDetector:
    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.interpreter = None
        self.input_details = None
        self.output_details = None
        self.input_shape = None

    def load(self) -> bool:
        """Load the TFLite model."""
        try:
            self.interpreter = Interpreter(model_path=self.model_path)
            self.interpreter.allocate_tensors()

            self.input_details = self.interpreter.get_input_details()
            self.output_details = self.interpreter.get_output_details()
            self.input_shape = self.input_details[0]['shape'][1:3]

            print(f"Model loaded: {self.model_path}")
            print(f"Input shape: {self.input_shape}")
            return True
        except Exception as e:
            print(f"Error loading model: {e}")
            return False

    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Preprocess frame for model input."""
        import cv2
        resized = cv2.resize(frame, (self.input_shape[1], self.input_shape[0]))
        input_data = np.expand_dims(resized, axis=0).astype(np.uint8)
        return input_data

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run detection and return obstacles with spatial info."""
        if self.interpreter is None:
            return []

        input_data = self.preprocess(frame)
        self.interpreter.set_tensor(self.input_details[0]['index'], input_data)
        self.interpreter.invoke()

        boxes = self.interpreter.get_tensor(self.output_details[0]['index'])[0]
        classes = self.interpreter.get_tensor(self.output_details[1]['index'])[0]
        scores = self.interpreter.get_tensor(self.output_details[2]['index'])[0]

        detections = []
        for i in range(len(scores)):
            if scores[i] >= self.confidence_threshold:
                class_id = int(classes[i])
                label = COCO_LABELS.get(class_id, f"object_{class_id}")

                if label in OBSTACLE_LABELS:
                    detection = Detection(
                        label=label,
                        confidence=float(scores[i]),
                        bbox=tuple(boxes[i])
                    )
                    detections.append(detection)

        # Sort by distance (closest first)
        distance_order = {'very close': 0, 'close': 1, 'nearby': 2, 'far': 3}
        detections.sort(key=lambda d: distance_order.get(d.distance, 4))

        return detections

    def detect_all(self, frame: np.ndarray) -> list[Detection]:
        """Detect all objects (not just obstacles)."""
        if self.interpreter is None:
            return []

        input_data = self.preprocess(frame)
        self.interpreter.set_tensor(self.input_details[0]['index'], input_data)
        self.interpreter.invoke()

        boxes = self.interpreter.get_tensor(self.output_details[0]['index'])[0]
        classes = self.interpreter.get_tensor(self.output_details[1]['index'])[0]
        scores = self.interpreter.get_tensor(self.output_details[2]['index'])[0]

        detections = []
        for i in range(len(scores)):
            if scores[i] >= self.confidence_threshold:
                class_id = int(classes[i])
                label = COCO_LABELS.get(class_id, f"object_{class_id}")
                detection = Detection(
                    label=label,
                    confidence=float(scores[i]),
                    bbox=tuple(boxes[i])
                )
                detections.append(detection)

        return detections
