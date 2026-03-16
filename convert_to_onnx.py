"""
Convert swift_UQ.pt DETECTION model to ONNX INT8 format
"""
import torch
from pathlib import Path
import onnx
from onnxruntime.quantization import quantize_dynamic, QuantType

def load_detection_model(model_path):
    """Load YOLO detection model"""
    print(f"Loading detection model from: {model_path}")

    try:
        # Load with weights_only=False since it's a trusted Ultralytics model
        checkpoint = torch.load(model_path, map_location='cpu', weights_only=False)

        print("\n=== Model Structure ===")

        if isinstance(checkpoint, dict):
            print(f"Checkpoint keys: {checkpoint.keys()}")

            # Check if it's an Ultralytics model
            if 'model' in checkpoint:
                model = checkpoint['model']
                print(f"Model type: {type(model)}")
                print(f"Model name: {model.__class__.__name__}")

                # Float model for ONNX export
                if hasattr(model, 'float'):
                    model = model.float()

                if hasattr(model, 'fuse'):
                    print("Fusing model layers...")
                    model.fuse()

                return model
            else:
                print("This appears to be a state dict, not a full model")
                return None
        else:
            # Already a model object
            print(f"Model type: {type(checkpoint)}")
            if hasattr(checkpoint, 'float'):
                checkpoint = checkpoint.float()
            if hasattr(checkpoint, 'fuse'):
                checkpoint.fuse()
            return checkpoint

    except Exception as e:
        print(f"Error loading model: {e}")
        import traceback
        traceback.print_exc()
        return None

def convert_detection_to_onnx(model, output_path, input_size=(1, 3, 1024, 1024)):
    """Convert YOLO detection model to ONNX"""

    try:
        # Set to evaluation mode
        model.eval()

        # Create dummy input (detection models typically use 1024x1024)
        dummy_input = torch.randn(input_size)

        print(f"\nExporting detection model to ONNX: {output_path}")
        print(f"Input shape: {input_size}")

        # Export to ONNX
        torch.onnx.export(
            model,
            dummy_input,
            output_path,
            export_params=True,
            opset_version=13,
            do_constant_folding=True,
            input_names=['images'],
            output_names=['output'],
            dynamic_axes={
                'images': {0: 'batch_size'},
                'output': {0: 'batch_size'}
            }
        )

        print(f"✓ Successfully exported to {output_path}")

        # Verify ONNX model
        onnx_model = onnx.load(output_path)
        onnx.checker.check_model(onnx_model)
        print("✓ ONNX model is valid")

        # Print input/output info
        print("\nONNX Model Info:")
        print(f"  Inputs: {[i.name for i in onnx_model.graph.input]}")
        print(f"  Outputs: {[o.name for o in onnx_model.graph.output]}")

        return True

    except Exception as e:
        print(f"Error during conversion: {e}")
        import traceback
        traceback.print_exc()
        return False

def quantize_to_int8(input_path, output_path):
    """Apply INT8 dynamic quantization to ONNX model"""
    print(f"\n=== INT8 Quantization ===")
    print(f"Input: {input_path}")
    print(f"Output: {output_path}")

    try:
        # Apply dynamic quantization (weights only)
        quantize_dynamic(
            model_input=str(input_path),
            model_output=str(output_path),
            weight_type=QuantType.QInt8
        )

        # Compare file sizes
        import os
        original_size = os.path.getsize(input_path) / (1024 * 1024)
        quantized_size = os.path.getsize(output_path) / (1024 * 1024)
        compression = (1 - quantized_size / original_size) * 100

        print(f"✓ Quantization complete!")
        print(f"  Original size: {original_size:.2f} MB")
        print(f"  Quantized size: {quantized_size:.2f} MB")
        print(f"  Compression: {compression:.1f}%")

        return True

    except Exception as e:
        print(f"Error during quantization: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Paths for DETECTION model
    model_path = Path(__file__).parent / "models" / "swift_UQ.pt"
    temp_onnx = Path(__file__).parent / "models" / "swift_detection_fp32.onnx"
    output_path = Path(__file__).parent / "models" / "swift_detection_int8.onnx"

    print("=== YOLO Detection Model: PyTorch to ONNX INT8 ===\n")

    if not model_path.exists():
        print(f"Error: Model file not found: {model_path}")
        exit(1)

    # Step 1: Load detection model
    model = load_detection_model(model_path)
    if model is None:
        print("❌ Failed to load detection model")
        exit(1)

    # Step 2: Convert to ONNX (FP32)
    success = convert_detection_to_onnx(model, temp_onnx, input_size=(1, 3, 1024, 1024))
    if not success:
        print("❌ Conversion to ONNX failed")
        exit(1)

    # Step 3: Quantize to INT8
    success = quantize_to_int8(temp_onnx, output_path)
    if not success:
        print("❌ Quantization failed")
        exit(1)

    print("\n✓ All steps complete!")
    print(f"\nGenerated files:")
    print(f"  FP32: {temp_onnx}")
    print(f"  INT8: {output_path}")
    print(f"\nThis is a DETECTION model, not a classifier.")
    print(f"Update swift.onnx with: {output_path.name}")
