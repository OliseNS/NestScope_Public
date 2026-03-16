"""
Convert swift_UQ.pt DETECTION model to ONNX FP16 format
"""
import torch
from pathlib import Path
import onnx
from onnx import numpy_helper
import numpy as np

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

                # Ensure model is in FP32 first
                print("Converting to FP32 for fusing...")
                if hasattr(model, 'float'):
                    model = model.float()

                # Fuse in FP32
                if hasattr(model, 'fuse'):
                    print("Fusing model layers...")
                    model.fuse()

                # Then convert to half precision (FP16)
                print("Converting model to FP16...")
                if hasattr(model, 'half'):
                    model = model.half()

                return model
            else:
                print("This appears to be a state dict, not a full model")
                return None
        else:
            # Already a model object
            print(f"Model type: {type(checkpoint)}")
            if hasattr(checkpoint, 'half'):
                checkpoint = checkpoint.half()
            if hasattr(checkpoint, 'fuse'):
                checkpoint.fuse()
            return checkpoint

    except Exception as e:
        print(f"Error loading model: {e}")
        import traceback
        traceback.print_exc()
        return None

def convert_detection_to_onnx_fp16(model, output_path, input_size=(1, 3, 1024, 1024)):
    """Convert YOLO detection model to ONNX FP16"""

    try:
        # Set to evaluation mode
        model.eval()

        # Create dummy input in half precision
        dummy_input = torch.randn(input_size, dtype=torch.float16)

        print(f"\nExporting detection model to ONNX FP16: {output_path}")
        print(f"Input shape: {input_size}")

        # Export to ONNX
        torch.onnx.export(
            model,
            dummy_input,
            output_path,
            export_params=True,
            opset_version=17,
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

        # Check file size
        import os
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"  Model size: {size_mb:.2f} MB")

        return True

    except Exception as e:
        print(f"Error during conversion: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Paths for DETECTION model
    model_path = Path(__file__).parent / "models" / "swift_UQ.pt"
    output_path = Path(__file__).parent / "models" / "swift_UQ.onnx"

    print("=== YOLO Detection Model: PyTorch to ONNX FP16 ===\n")

    if not model_path.exists():
        print(f"Error: Model file not found: {model_path}")
        exit(1)

    # Step 1: Load detection model
    model = load_detection_model(model_path)
    if model is None:
        print("❌ Failed to load detection model")
        exit(1)

    # Step 2: Convert to ONNX FP16
    success = convert_detection_to_onnx_fp16(model, output_path, input_size=(1, 3, 1024, 1024))
    if not success:
        print("❌ Conversion to ONNX failed")
        exit(1)

    print("\n✓ Conversion complete!")
    print(f"\nGenerated file:")
    print(f"  FP16: {output_path}")
    print(f"\nThis is a DETECTION model in FP16 format.")
    print(f"Update config to use: swift_UQ.onnx")
