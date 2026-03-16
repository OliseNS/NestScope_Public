#!/usr/bin/env python3
"""
Convert swift_cls_UQ.pt classifier to ONNX INT8 format
This is a 64-class general bird classifier (vs cls_swift.pt which is 25 Gulf Coast species)
"""

from ultralytics import YOLO
from pathlib import Path
import onnx
from onnxruntime.quantization import quantize_dynamic, QuantType

def main():
    models_dir = Path(__file__).parent / "models"
    pt_model = models_dir / "swift_cls_UQ.pt"
    onnx_fp32 = models_dir / "swift_cls_UQ.onnx"
    onnx_int8 = models_dir / "swift_cls_UQ_int8.onnx"

    print("="*70)
    print("Converting swift_cls_UQ.pt to ONNX INT8")
    print("64-class general bird classifier")
    print("="*70)

    # Check if PT model exists
    if not pt_model.exists():
        print(f"❌ Error: {pt_model} not found!")
        return

    # Step 1: Convert PyTorch to ONNX FP32 (if not exists)
    if not onnx_fp32.exists():
        print("\nStep 1: Converting PyTorch to ONNX (FP32)...")
        model = YOLO(str(pt_model))

        # Get class info
        print(f"  Model has {len(model.names)} classes")

        # Export to ONNX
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
    model_onnx = onnx.load(str(onnx_int8))
    onnx.checker.check_model(model_onnx)
    print("✓ Model is valid")

    # Size comparison
    int8_size = onnx_int8.stat().st_size / (1024 * 1024)
    reduction = ((fp32_size - int8_size) / fp32_size) * 100

    print("\n" + "="*70)
    print("CONVERSION COMPLETE")
    print("="*70)
    print(f"\nOriginal FP32: {fp32_size:.2f} MB")
    print(f"Quantized INT8: {int8_size:.2f} MB")
    print(f"Reduction: {reduction:.1f}%")
    print(f"\nOutput: {onnx_int8}")
    print("\nNext steps:")
    print("1. Update config.yaml to use swift_cls_UQ_int8.onnx")
    print("2. Update onnx-inference.js to load this model and use 64 classes")

if __name__ == "__main__":
    main()
