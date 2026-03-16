#!/usr/bin/env python3
"""Convert swift_UQ.pt PyTorch model to ONNX format using ultralytics."""

from ultralytics import YOLO

# Load the PyTorch model
model = YOLO("swift_UQ.pt")

# Export to ONNX format
model.export(format="onnx", imgsz=1024)

print("✓ Successfully converted swift_UQ.pt to ONNX format")
