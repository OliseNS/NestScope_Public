#!/usr/bin/env python3
"""
Convert existing ONNX models from FP32 to FP16 for faster inference.
This provides ~2x speed improvement with minimal accuracy loss.
"""

import onnx
from onnxconverter_common import float16
import sys
from pathlib import Path

def convert_model_to_fp16(input_path, output_path):
    """Convert an ONNX model from FP32 to FP16"""
    print(f"\n{'='*60}")
    print(f"Converting: {input_path.name}")
    print(f"{'='*60}")

    # Load the model
    print("Loading model...")
    model = onnx.load(str(input_path))

    # Check current precision
    fp32_count = sum(1 for t in model.graph.initializer if t.data_type == 1)
    fp16_count = sum(1 for t in model.graph.initializer if t.data_type == 10)
    total = len(model.graph.initializer)

    print(f"Current precision:")
    print(f"  FP32 tensors: {fp32_count}/{total}")
    print(f"  FP16 tensors: {fp16_count}/{total}")

    if fp16_count > fp32_count:
        print("✓ Model is already primarily FP16")
        return False

    # Convert to FP16
    print("\nConverting to FP16...")
    model_fp16 = float16.convert_float_to_float16(model)

    # Save the converted model
    print(f"Saving to: {output_path}")
    onnx.save(model_fp16, str(output_path))

    # Verify the converted model
    print("Verifying converted model...")
    model_check = onnx.load(str(output_path))
    onnx.checker.check_model(model_check)

    # Check new precision
    fp32_count_new = sum(1 for t in model_check.graph.initializer if t.data_type == 1)
    fp16_count_new = sum(1 for t in model_check.graph.initializer if t.data_type == 10)

    print(f"\nNew precision:")
    print(f"  FP32 tensors: {fp32_count_new}/{total}")
    print(f"  FP16 tensors: {fp16_count_new}/{total}")

    # File size comparison
    original_size = input_path.stat().st_size / (1024 * 1024)
    new_size = output_path.stat().st_size / (1024 * 1024)
    reduction = ((original_size - new_size) / original_size) * 100

    print(f"\nFile size:")
    print(f"  Original: {original_size:.2f} MB")
    print(f"  FP16:     {new_size:.2f} MB")
    print(f"  Reduction: {reduction:.1f}%")

    print("\n✓ Conversion successful!")
    return True

if __name__ == "__main__":
    models_dir = Path(__file__).parent / "models"

    # Models to convert
    models = [
        ("swift_UQ.onnx", "swift_UQ_fp16.onnx"),
        ("swift_cls_UQ.onnx", "swift_cls_UQ_fp16.onnx"),
    ]

    print("="*60)
    print("ONNX FP32 to FP16 Converter")
    print("="*60)
    print("\nThis will convert models to FP16 for ~2x faster inference")
    print("with minimal accuracy loss.\n")

    converted = []

    for input_name, output_name in models:
        input_path = models_dir / input_name
        output_path = models_dir / output_name

        if not input_path.exists():
            print(f"\n⚠️  Skipping {input_name} (not found)")
            continue

        try:
            if convert_model_to_fp16(input_path, output_path):
                converted.append(output_name)
        except Exception as e:
            print(f"\n❌ Error converting {input_name}: {e}")
            import traceback
            traceback.print_exc()

    # Summary
    print("\n" + "="*60)
    print("CONVERSION COMPLETE")
    print("="*60)

    if converted:
        print("\nConverted models:")
        for name in converted:
            print(f"  ✓ {name}")

        print("\nNext steps:")
        print("1. Update onnx-inference.js to use the FP16 models:")
        print("   - swift_UQ.onnx → swift_UQ_fp16.onnx")
        print("   - swift_cls_UQ.onnx → swift_cls_UQ_fp16.onnx")
        print("\n2. Test the models in the browser to ensure they work correctly")
        print("\n3. If successful, you can optionally replace the original files")
    else:
        print("\nNo models were converted (already FP16 or not found)")
