#!/usr/bin/env python3
"""
Convert cls_swift.pt classifier to ONNX INT8 format
"""

from ultralytics import YOLO
from pathlib import Path
import onnx
from onnxruntime.quantization import quantize_dynamic, QuantType

def main():
    models_dir = Path(__file__).parent / "models"
    pt_model = models_dir / "cls_swift.pt"
    onnx_fp32 = models_dir / "cls_swift.onnx"
    onnx_int8 = models_dir / "cls_swift_int8.onnx"

    print("="*60)
    print("Converting cls_swift.pt to ONNX INT8")
    print("="*60)

    # Step 1: Convert PyTorch to ONNX FP32
    if not onnx_fp32.exists():
        print("\nStep 1: Converting PyTorch to ONNX (FP32)...")
        model = YOLO(str(pt_model))
        model.export(format="onnx", imgsz=224, opset=17)
        print(f"✓ ONNX FP32 model created: {onnx_fp32}")
    else:
        print(f"\nStep 1: ONNX FP32 model already exists: {onnx_fp32}")

    # Check size
    fp32_size = onnx_fp32.stat().st_size / (1024 * 1024)
    print(f"  FP32 model size: {fp32_size:.2f} MB")

    # Step 2: Quantize to INT8
    print("\nStep 2: Quantizing to INT8...")
    quantize_dynamic(
        model_input=str(onnx_fp32),
        model_output=str(onnx_int8),
        weight_type=QuantType.QUInt8,
    )

    # Verify
    print("\nStep 3: Verifying quantized model...")
    model = onnx.load(str(onnx_int8))
    onnx.checker.check_model(model)
    print("✓ Model is valid")

    # Size comparison
    int8_size = onnx_int8.stat().st_size / (1024 * 1024)
    reduction = ((fp32_size - int8_size) / fp32_size) * 100

    print("\n" + "="*60)
    print("CONVERSION COMPLETE")
    print("="*60)
    print(f"\nOriginal FP32: {fp32_size:.2f} MB")
    print(f"Quantized INT8: {int8_size:.2f} MB")
    print(f"Reduction: {reduction:.1f}%")
    print(f"\nOutput: {onnx_int8}")
    print("\nNext steps:")
    print("1. Update config.yaml to use cls_swift_int8.onnx")
    print("2. Update onnx-inference.js to load this model")
    print("3. Add API endpoint in main.py if needed")

if __name__ == "__main__":
    main()
