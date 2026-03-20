"""
DEVELOPMENT SCRIPT - NOT USED IN PRODUCTION
Requires: pip install -r requirements-dev.txt
This script pre-generates inference results for examples.
Production runtime uses client-side ONNX.js inference (no Python ML deps needed).
"""
import json
import os
import base64
import time
from pathlib import Path
from ultralytics import YOLO
import cv2
import numpy as np
from sahi import AutoDetectionModel
from sahi.predict import get_sliced_prediction

def generate_vision_real_fastrun():
    """Run real inference on all example images and generate fastrun data using SAHI."""
    print("🚀 Starting real NestVision inference for examples with SAHI...")
    
    # Path settings
    base_path = Path(__file__).parent
    examples_dir = base_path / "webapp" / "static" / "examples"
    output_json = base_path / "webapp" / "static" / "data" / "fastrun_vision.json"
    annotated_dir = examples_dir / "annotated"
    
    # Ensure directories exist
    os.makedirs(annotated_dir, exist_ok=True)
    os.makedirs(output_json.parent, exist_ok=True)
    
    # Load models
    print("📦 Loading models with Ultralytics and SAHI...")
    try:
        # Load Swift detection model using SAHI
        # Using swift_UQ.onnx as requested, conf=0.25
        # The user mentioned "maximum accuracy", so we'll use swift_UQ.onnx
        from sahi.auto_model import AutoDetectionModel
        detection_model = AutoDetectionModel.from_pretrained(
            model_type='ultralytics',
            model_path=str(base_path / "models" / "swift_UQ.onnx"),
            confidence_threshold=0.25,
            device="cpu"  # CPU is safer and confirmed available
        )
        
        # Load SwiftID classification model (YOLOv8-based ONNX)
        classifier = YOLO(str(base_path / "models" / "classifier_swift.onnx"), task="classify")
        
        print("✓ Models loaded successfully")
    except Exception as e:
        print(f"❌ Failed to load models: {e}")
        return

    # Species names mapping
    species_names = {
        0: "American Oystercatcher", 1: "American White Pelican", 
        2: "Black-crowned Night Heron", 3: "Black Skimmer", 
        4: "Brown Pelican", 5: "Cattle Egret", 6: "Caspian Tern", 
        7: "Double-crested Cormorant", 8: "Forster's Tern", 
        9: "Great Blue Heron", 10: "Gull-billed Tern", 
        11: "Great Egret", 12: "Great/Snowy Egret", 
        13: "Laughing Gull", 14: "Least Tern", 
        15: "Neotropic Cormorant", 16: "Reddish Egret", 
        17: "Roseate Spoonbill", 18: "Royal Tern", 
        19: "Sandwich Tern", 20: "Snowy Egret", 
        21: "Sooty Tern", 22: "Tricolored Heron", 
        23: "White-faced Ibis", 24: "White Ibis"
    }

    results = []
    
    # Get all example images
    image_files = sorted(list(examples_dir.glob("*.jpg")))
    if not image_files:
        print(f"⚠️ No images found in {examples_dir}")
        return

    print(f"🖼️ Found {len(image_files)} example images")
    
    for image_path in image_files:
        if "annotated" in str(image_path): continue
        
        filename = image_path.name
        print(f"  🔍 Processing {filename} with SAHI...")
        
        start_time = time.time()
        
        # 1. Run Sliced Detection (SAHI)
        # Using 1024x1024 tiles as requested
        # overlap_height_ratio and overlap_width_ratio set for better coverage
        try:
            sahi_results = get_sliced_prediction(
                str(image_path),
                detection_model,
                slice_height=1024,
                slice_width=1024,
                overlap_height_ratio=0.2,
                overlap_width_ratio=0.2,
                verbose=0
            )
            
            object_predictions = sahi_results.object_prediction_list
        except Exception as e:
            print(f"    ❌ SAHI inference failed for {filename}: {e}")
            continue
        
        if not object_predictions:
            print(f"    ⚠️ No detections for {filename}")
            results.append({
                "filename": filename,
                "bird_count": 0,
                "detections": [],
                "species_summary": {},
                "inference_time": time.time() - start_time,
                "annotated_image_base64": "...",
                "sahi_tiles": 1
            })
            continue

        # Load image with OpenCV for cropping and annotation
        img = cv2.imread(str(image_path))
        if img is None:
            print(f"    ❌ Could not read image {filename}")
            continue
            
        img_h, img_w = img.shape[:2]
        
        detections = []
        species_summary = {}
        
        # 2. Process each detection and classify
        print(f"    🐦 Found {len(object_predictions)} birds, identifying species...")
        
        for i, pred in enumerate(object_predictions):
            # Coordinates from SAHI are [minx, miny, maxx, maxy]
            x1, y1, x2, y2 = pred.bbox.minx, pred.bbox.miny, pred.bbox.maxx, pred.bbox.maxy
            conf = pred.score.value
            
            # Ensure within image bounds and convert to int
            ix1, iy1 = max(0, int(x1)), max(0, int(y1))
            ix2, iy2 = min(img_w, int(x2)), min(img_h, int(y2))
            
            if ix2 <= ix1 or iy2 <= iy1: continue
            
            crop = img[iy1:iy2, ix1:ix2]
            
            # 3. Run Classification (SwiftID)
            try:
                # YOLOv8 classification expects imgsz=224 by default
                cls_results = classifier.predict(source=crop, imgsz=224, verbose=False)
                if cls_results and len(cls_results) > 0 and cls_results[0].probs is not None:
                    top1_idx = int(cls_results[0].probs.top1)
                    label = species_names.get(top1_idx, "Unknown Bird")
                else:
                    label = "Bird"
            except Exception as e:
                label = "Bird"
            
            detections.append({
                "bbox": [float(ix1), float(iy1), float(ix2), float(iy2)],
                "confidence": float(conf),
                "label": label,
                "class_id": 0 
            })
            
            # Update summary
            species_summary[label] = species_summary.get(label, 0) + 1
        
        # 4. Create annotated image
        annotated_img = img.copy()
        for det in detections:
            x1, y1, x2, y2 = map(int, det["bbox"])
            label = det["label"]
            conf = det["confidence"]
            
            # Draw box (team color #4F9FA3)
            cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (163, 159, 79), 3)
            
            # Draw label
            label_text = f"{label} {conf:.2f}"
            (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.rectangle(annotated_img, (x1, y1-th-10), (x1+tw+10, y1), (163, 159, 79), -1)
            cv2.putText(annotated_img, label_text, (x1+5, y1-7), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # Save annotated image as file
        annotated_path = annotated_dir / filename
        cv2.imwrite(str(annotated_path), annotated_img)
        
        # Convert to small base64 for JSON (resized to 800px width for efficiency)
        scale = 800 / img_w
        small_annotated = cv2.resize(annotated_img, (0, 0), fx=scale, fy=scale)
        _, buffer = cv2.imencode(".jpg", small_annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        base64_img = base64.b64encode(buffer).decode("utf-8")
        
        # Count tiles: SAHI usually logs this or we can estimate
        # Based on 1024x1024 slices
        nx = int(np.ceil(img_w / (1024 * 0.8))) # considering 0.2 overlap
        ny = int(np.ceil(img_h / (1024 * 0.8)))
        num_tiles = nx * ny
        
        results.append({
            "filename": filename,
            "bird_count": len(detections),
            "detections": detections,
            "species_summary": species_summary,
            "inference_time": time.time() - start_time,
            "annotated_image_base64": base64_img,
            "sahi_tiles": num_tiles,
            "annotated_url": f"/static/examples/annotated/{filename}"
        })
        
        print(f"    ✅ Complete: {len(detections)} birds found in {time.time() - start_time:.2f}s")

    # Save JSON output
    with open(output_json, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✨ Successfully generated {len(results)} real SAHI fast-run results.")
    print(f"📁 JSON: {output_json}")
    print(f"📁 Annotated images: {annotated_dir}")

if __name__ == "__main__":
    generate_vision_real_fastrun()
