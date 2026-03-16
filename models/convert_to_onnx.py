#!/usr/bin/env python3
"""Convert swift_UQ.pt PyTorch model to ONNX format using ultralytics."""

from ultralytics import YOLO

# Load the PyTorch model
model = YOLO("swift_UQ.pt")

# Export to ONNX format with opset 17 for better browser compatibility
# opset 17 is widely supported by ONNX Runtime Web
model.export(format="onnx", imgsz=1024, opset=17)

print("✓ Successfully converted swift_UQ.pt to ONNX format with opset 17")
