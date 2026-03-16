#!/usr/bin/env python3
"""Convert swift_cls_UQ.pt classifier to ONNX FP16 format."""

from ultralytics import YOLO

# Load the classifier model
model = YOLO("swift_cls_UQ.pt")

# Export to ONNX format with FP16 for faster inference
# opset 17 is widely supported by ONNX Runtime Web
# half=True converts weights to FP16 for ~2x speed improvement
model.export(format="onnx", imgsz=224, opset=17, half=True)

print("✓ Successfully converted swift_cls_UQ.pt to ONNX FP16 format with opset 17")
print("  FP16 will provide faster inference with minimal accuracy loss")
