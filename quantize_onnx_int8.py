#!/usr/bin/env python3
"""
Quantize ONNX models to INT8 for faster inference with better browser compatibility.
INT8 quantization provides ~4x speed improvement and ~75% size reduction.
"""

import onnx
from onnxruntime.quantization import quantize_dynamic, QuantType
from pathlib import Path
import sys

def quantize_model_int8(input_path, output_path):
    """Quantize an ONNX model to INT8 using dynamic quantization"""
    print(f"\n{'='*60}")
    print(f"Quantizing: {input_path.name}")
    print(f"{'='*60}")

    if not input_path.exists():
        print(f"❌ Model not found: {input_path}")
        return False

    # Load and check original model
    print("Loading original model...")
    model = onnx.load(str(input_path))
    onnx.checker.check_model(model)

    original_size = input_path.stat().st_size / (1024 * 1024)
    print(f"Original model size: {original_size:.2f} MB")

    # Perform dynamic quantization
    print("\nQuantizing to INT8 (dynamic quantization)...")
    print("  - Weights: INT8")
    print("  - Activations: computed dynamically at runtime")

    try:
        quantize_dynamic(
            model_input=str(input_path),
            model_output=str(output_path),
            weight_type=QuantType.QUInt8,  # Quantize weights to uint8
        )

        # Verify quantized model
        print("Verifying quantized model...")
        quantized_model = onnx.load(str(output_path))
        onnx.checker.check_model(quantized_model)

        # Size comparison
        quantized_size = output_path.stat().st_size / (1024 * 1024)
        reduction = ((original_size - quantized_size) / original_size) * 100

        print(f"\n✓ Quantization successful!")
        print(f"  Original: {original_size:.2f} MB")
        print(f"  INT8:     {quantized_size:.2f} MB")
        print(f"  Reduction: {reduction:.1f}%")

        return True

    except Exception as e:
        print(f"\n❌ Quantization failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    models_dir = Path(__file__).parent / "models"

    # Models to quantize
    models = [
        ("swift_UQ.onnx", "swift_UQ_int8.onnx"),
        ("swift_cls_UQ.onnx", "swift_cls_UQ_int8.onnx"),
    ]

    print("="*60)
    print("ONNX INT8 Dynamic Quantization")
    print("="*60)
    print("\nDynamic quantization:")
    print("  - Quantizes weights to INT8 (stored in model)")
    print("  - Activations computed in FP32, converted to INT8 at runtime")
    print("  - Best browser compatibility (works in WASM/WebGL)")
    print("  - ~4x faster inference, ~75% smaller models")
    print("  - Minimal accuracy loss (<1% typically)")
    print()

    quantized = []

    for input_name, output_name in models:
        input_path = models_dir / input_name
        output_path = models_dir / output_name

        if quantize_model_int8(input_path, output_path):
            quantized.append(output_name)

    # Summary
    print("\n" + "="*60)
    print("QUANTIZATION COMPLETE")
    print("="*60)

    if quantized:
        print("\nQuantized models:")
        for name in quantized:
            print(f"  ✓ {name}")

        print("\nNext steps:")
        print("1. Test INT8 models in the browser")
        print("2. Update onnx-inference.js to use INT8 models:")
        print("   - swift_UQ.onnx → swift_UQ_int8.onnx")
        print("   - swift_cls_UQ.onnx → swift_cls_UQ_int8.onnx")
        print("\n3. INT8 should work with WASM/WebGL backends")
        print("4. If accuracy is acceptable, replace original models")
    else:
        print("\nNo models were quantized")
