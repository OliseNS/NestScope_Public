# Browser Model Optimization Options

## Current Issue
FP16 models converted with `onnxconverter-common` have type mismatches in ONNX Runtime Web because they create mixed-precision graphs that aren't fully compatible with browser execution.

## Available Options for Optimization

### 1. ✅ ONNX INT8 Dynamic Quantization (RECOMMENDED)
**Best option for browser compatibility**

- **Pros:**
  - Works with current ONNX Runtime Web setup
  - ~4x faster inference
  - ~75% model size reduction
  - Excellent browser compatibility (WASM/WebGL)
  - Minimal accuracy loss (<1% typically)
  - Easy to implement

- **Cons:**
  - Slightly less aggressive than FP16 (~75% vs ~50% size reduction)
  - Still uses FP32 for some operations

- **How to use:**
  ```bash
  python quantize_onnx_int8.py
  ```

### 2. ⚠️ ONNX Runtime Quantization (Static INT8)
**More aggressive quantization**

- **Pros:**
  - Even faster than dynamic quantization
  - Smallest model size
  - Full INT8 precision

- **Cons:**
  - Requires calibration dataset
  - More complex setup
  - May have accuracy degradation
  - Not all ops supported in browser

- **Implementation:**
  Requires representative dataset for calibration. More complex but possible.

### 3. 🚀 WebGPU Backend with Native FP16
**Future-proof option**

- **Pros:**
  - Native FP16 support in WebGPU
  - Best performance potential
  - ~2x speed, ~50% size reduction

- **Cons:**
  - WebGPU not available in all browsers yet (Chrome 113+, Edge 113+)
  - Models need proper export from PyTorch
  - Fallback to WASM needed for older browsers

- **Implementation:**
  1. Export from Ultralytics with proper FP16:
     ```python
     model.export(format="onnx", half=True, simplify=True)
     ```
  2. Use WebGPU execution provider in ONNX Runtime Web
  3. Provide WASM fallback

### 4. 📱 TensorFlow.js + TFLite (LiteRT)
**Alternative framework**

- **Pros:**
  - Excellent INT8 and FP16 support
  - TFLite has great mobile/browser optimization
  - Good documentation and tooling
  - Can use quantization-aware training

- **Cons:**
  - Requires converting models from PyTorch → ONNX → TensorFlow → TFLite
  - Different inference API (full rewrite of onnx-inference.js)
  - Larger bundle size (need to load TensorFlow.js)
  - More complexity

- **Implementation:**
  ```bash
  # Convert PyTorch → ONNX → TensorFlow → TFLite
  python -m tf2onnx.convert --opset 13 ...
  # Then quantize with TFLite converter
  ```

### 5. 🔧 ONNX Web with Proper FP16 Export
**Fix the FP16 issue**

- **Pros:**
  - Better than mixed precision conversion
  - Good speed improvement
  - Browser compatible

- **Cons:**
  - Need access to original .pt models
  - Requires PyTorch/Ultralytics with proper half() support
  - May still have some compatibility issues

- **Implementation:**
  ```python
  from ultralytics import YOLO
  model = YOLO("model.pt")
  model.export(
      format="onnx",
      imgsz=1024,
      half=True,        # FP16
      simplify=True,    # Simplify graph
      opset=17
  )
  ```

## Recommended Approach

### Phase 1: INT8 Quantization (Immediate)
1. ✅ Use `quantize_onnx_int8.py` to create INT8 models
2. ✅ Test in browser with existing code
3. ✅ Measure speed improvement and accuracy
4. ✅ Deploy if results are good

### Phase 2: WebGPU (Future)
1. Add WebGPU backend option
2. Export proper FP16 models from PyTorch
3. Provide fallback to WASM for older browsers

### Phase 3: Consider TFLite (Optional)
Only if INT8 quantization isn't sufficient and you need maximum speed.

## Testing INT8 Models

After running quantization:

```javascript
// In onnx-inference.js, update model paths:
this.detectionSession = await ort.InferenceSession.create('/models/swift_UQ_int8.onnx', sessionOptions);
this.classifierSession = await ort.InferenceSession.create('/models/swift_cls_UQ_int8.onnx', sessionOptions);
```

## Performance Expectations

| Format | Size vs FP32 | Speed vs FP32 | Browser Support | Accuracy Loss |
|--------|--------------|---------------|-----------------|---------------|
| FP32 (current) | 100% | 1.0x | ✅ Excellent | 0% |
| FP16 (broken) | ~50% | ~2.0x | ⚠️ Limited | <0.1% |
| INT8 Dynamic | ~25% | ~4.0x | ✅ Excellent | <1% |
| INT8 Static | ~25% | ~5.0x | ⚠️ Good | 1-2% |
| TFLite INT8 | ~25% | ~4.5x | ⚠️ Good | <1% |

## Conclusion

**Start with INT8 dynamic quantization** - it's the easiest to implement, has excellent browser compatibility, and provides significant speed improvements with minimal accuracy loss.
