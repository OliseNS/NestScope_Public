# ONNX Model Conversion

## Converting swift_UQ.pt to ONNX

The `swift_UQ.pt` PyTorch model needs to be converted to ONNX format for browser-based inference.

### Prerequisites

Install PyTorch and ONNX:

```bash
pip install torch torchvision onnx
```

### Running the Conversion

```bash
python3 convert_to_onnx.py
```

This will:
1. Load the `models/swift_UQ.pt` PyTorch model
2. Inspect its structure and architecture
3. Convert it to `models/classifier_swift_new.onnx`
4. Verify the ONNX model is valid

### Troubleshooting

**Issue: Classification always returns "UNKNOWN"**

This can happen if:
- The model input/output names don't match expectations
- The input preprocessing is incorrect
- The model architecture doesn't match the loaded weights

The updated JavaScript code (`webapp/static/js/onnx-inference.js`) now includes extensive debugging:
- Logs model input/output names on load
- Logs classification output shapes and scores
- Shows raw class indices ("Class 0", "Class 1", etc.)

Check the browser console for detailed inference logs.

**Issue: Model architecture mismatch**

The conversion script attempts to infer the model architecture from the checkpoint. If this fails, you may need to:
1. Define the exact model architecture in `convert_to_onnx.py`
2. Match the architecture used during training

### Current Classifier Behavior

The classifier now outputs raw class indices (0-6) displayed as "Class X" instead of mapping to species names. This helps debug classification issues and see the actual model predictions.

The species groups are:
- 0: COLOR_WADER
- 1: DARK
- 2: GULL
- 3: PELICAN
- 4: SHOREBIRD
- 5: TERN
- 6: WHITE_WADER

Bounding box colors are still determined by the species group for visual consistency.
