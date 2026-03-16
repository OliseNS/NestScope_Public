#!/usr/bin/env python3
"""Convert swift_cls_UQ.pt classifier to ONNX format."""

from ultralytics import YOLO

# Load the classifier model
model = YOLO("swift_cls_UQ.pt")

# Export to ONNX format with opset 17 for browser compatibility
model.export(format="onnx", imgsz=224, opset=17)

print("✓ Successfully converted swift_cls_UQ.pt to ONNX format with opset 17")
