"""
Download pre-trained TFLite model for object detection.
Uses MobileNet SSD trained on COCO dataset - optimized for edge devices.
"""

import urllib.request
import zipfile
import os
from pathlib import Path


MODEL_URL = "https://storage.googleapis.com/download.tensorflow.org/models/tflite/coco_ssd_mobilenet_v1_1.0_quant_2018_06_29.zip"
MODEL_DIR = Path("models")
MODEL_NAME = "ssd_mobilenet_v1.tflite"


def download_model():
    """Download and extract the TFLite model."""
    MODEL_DIR.mkdir(exist_ok=True)

    model_path = MODEL_DIR / MODEL_NAME
    if model_path.exists():
        print(f"Model already exists: {model_path}")
        return str(model_path)

    zip_path = MODEL_DIR / "model.zip"

    print(f"Downloading model from {MODEL_URL}...")
    try:
        urllib.request.urlretrieve(MODEL_URL, zip_path)
        print("Download complete.")
    except Exception as e:
        print(f"Download failed: {e}")
        return None

    print("Extracting model...")
    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(MODEL_DIR)

        # Rename to standard name
        extracted_model = MODEL_DIR / "detect.tflite"
        if extracted_model.exists():
            extracted_model.rename(model_path)

        # Cleanup
        zip_path.unlink()

        print(f"Model ready: {model_path}")
        return str(model_path)

    except Exception as e:
        print(f"Extraction failed: {e}")
        return None


if __name__ == "__main__":
    download_model()
