"""
Convert PyTorch classifier model to ONNX format
"""
import torch
import torch.nn as nn
from pathlib import Path

# Define the model architecture (ResNet-like classifier)
class BirdClassifier(nn.Module):
    def __init__(self, num_classes=7):
        super(BirdClassifier, self).__init__()
        # This is a placeholder - we'll load the actual architecture from the .pt file
        self.features = nn.Sequential(
            nn.Conv2d(3, 64, kernel_size=7, stride=2, padding=3),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(kernel_size=3, stride=2, padding=1),
        )
        self.avgpool = nn.AdaptiveAvgPool2d((1, 1))
        self.fc = nn.Linear(64, num_classes)

    def forward(self, x):
        x = self.features(x)
        x = self.avgpool(x)
        x = torch.flatten(x, 1)
        x = self.fc(x)
        return x

def load_and_inspect_model(model_path):
    """Load PyTorch model and inspect its structure"""
    print(f"Loading model from: {model_path}")

    # Try loading the state dict
    try:
        checkpoint = torch.load(model_path, map_location='cpu')

        # Inspect checkpoint structure
        print("\n=== Checkpoint Structure ===")
        if isinstance(checkpoint, dict):
            print(f"Keys in checkpoint: {checkpoint.keys()}")
            if 'model_state_dict' in checkpoint:
                state_dict = checkpoint['model_state_dict']
                print("\nModel State Dict Keys:")
            elif 'state_dict' in checkpoint:
                state_dict = checkpoint['state_dict']
                print("\nState Dict Keys:")
            else:
                # Assume the checkpoint itself is the state dict
                state_dict = checkpoint
                print("\nDirect State Dict Keys:")
        else:
            # It's a model object
            print("Checkpoint is a model object")
            state_dict = checkpoint.state_dict() if hasattr(checkpoint, 'state_dict') else None

        if state_dict:
            for key, value in list(state_dict.items())[:10]:  # Show first 10
                print(f"  {key}: {value.shape if hasattr(value, 'shape') else type(value)}")

            # Count total parameters
            total_params = sum(p.numel() for p in state_dict.values() if hasattr(p, 'numel'))
            print(f"\nTotal parameters: {total_params:,}")

            # Try to infer number of classes from final layer
            fc_keys = [k for k in state_dict.keys() if 'fc' in k.lower() or 'classifier' in k.lower()]
            if fc_keys:
                final_key = fc_keys[-1]
                final_weight = state_dict[final_key]
                if hasattr(final_weight, 'shape'):
                    num_classes = final_weight.shape[0]
                    print(f"\nInferred number of classes from '{final_key}': {num_classes}")
                    return checkpoint, state_dict, num_classes

        return checkpoint, state_dict, None

    except Exception as e:
        print(f"Error loading model: {e}")
        import traceback
        traceback.print_exc()
        return None, None, None

def convert_to_onnx(model_path, output_path, input_size=(1, 3, 224, 224)):
    """Convert PyTorch model to ONNX"""

    # Load and inspect the model
    checkpoint, state_dict, num_classes = load_and_inspect_model(model_path)

    if checkpoint is None:
        print("Failed to load model")
        return False

    # Try to load the model
    try:
        # If checkpoint is already a model
        if isinstance(checkpoint, nn.Module):
            model = checkpoint
        else:
            # Try to create model from state dict
            # You may need to adjust this based on the actual model architecture
            if num_classes:
                print(f"\nCreating model with {num_classes} classes...")
                model = BirdClassifier(num_classes=num_classes)

                # Try to load state dict
                if state_dict:
                    try:
                        model.load_state_dict(state_dict)
                        print("✓ Successfully loaded state dict")
                    except RuntimeError as e:
                        print(f"Warning: Could not load state dict directly: {e}")
                        print("The model architecture might not match. Trying partial load...")
                        model.load_state_dict(state_dict, strict=False)
            else:
                print("Could not determine model architecture")
                return False

        # Set to evaluation mode
        model.eval()

        # Create dummy input
        dummy_input = torch.randn(input_size)

        print(f"\nExporting to ONNX: {output_path}")
        print(f"Input shape: {input_size}")

        # Export to ONNX
        torch.onnx.export(
            model,
            dummy_input,
            output_path,
            export_params=True,
            opset_version=12,
            do_constant_folding=True,
            input_names=['input'],
            output_names=['output'],
            dynamic_axes={
                'input': {0: 'batch_size'},
                'output': {0: 'batch_size'}
            }
        )

        print(f"✓ Successfully exported to {output_path}")

        # Verify ONNX model
        try:
            import onnx
            onnx_model = onnx.load(output_path)
            onnx.checker.check_model(onnx_model)
            print("✓ ONNX model is valid")

            # Print input/output info
            print("\nONNX Model Info:")
            print(f"  Inputs: {[i.name for i in onnx_model.graph.input]}")
            print(f"  Outputs: {[o.name for o in onnx_model.graph.output]}")

        except ImportError:
            print("Warning: onnx package not installed, skipping verification")

        return True

    except Exception as e:
        print(f"Error during conversion: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # Paths
    model_path = Path(__file__).parent / "models" / "swift_UQ.pt"
    output_path = Path(__file__).parent / "models" / "classifier_swift_new.onnx"

    print("=== PyTorch to ONNX Converter ===\n")

    if not model_path.exists():
        print(f"Error: Model file not found: {model_path}")
        exit(1)

    # Convert
    success = convert_to_onnx(model_path, output_path)

    if success:
        print("\n✓ Conversion complete!")
        print(f"\nTo use the new model, replace:")
        print(f"  {model_path.parent / 'classifier_swift.onnx'}")
        print(f"with:")
        print(f"  {output_path}")
    else:
        print("\n❌ Conversion failed")
