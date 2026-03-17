import json
import os
import base64
import time
from pathlib import Path
from ultralytics import YOLO
import cv2
import numpy as np

def generate_vision_real_prerun():
    """Run real inference on all example images and generate prerun data."""
    print("🚀 Starting real NestVision inference for examples...")
    
    # Path settings
    base_path = Path(__file__).parent
    examples_dir = base_path / "webapp" / "static" / "examples"
    output_json = base_path / "webapp" / "static" / "data" / "prerun_vision.json"
    annotated_dir = examples_dir / "annotated"
    
    # Ensure directories exist
    os.makedirs(annotated_dir, exist_ok=True)
    os.makedirs(output_json.parent, exist_ok=True)
    
    # Load models
    print("📦 Loading models with Ultralytics...")
    try:
        # Load Swift detection model (YOLOv8-based ONNX)
        detector = YOLO(str(base_path / "models" / "swift_UQ_int8.onnx"), task="detect")
        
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
        print(f"  🔍 Processing {filename}...")
        
        start_time = time.time()
        
        # 1. Run Detection (Swift)
        # Use conf=0.25, imgsz=1024 as in client-side
        det_results = detector.predict(source=str(image_path), conf=0.25, imgsz=1024, verbose=False)
        
        if not det_results:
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

        result = det_results[0]
        boxes = result.boxes
        
        detections = []
        species_summary = {}
        
        # Load image with OpenCV for cropping and annotation
        img = cv2.imread(str(image_path))
        img_h, img_w = img.shape[:2]
        
        # 2. Process each detection and classify
        print(f"    🐦 Found {len(boxes)} birds, identifying species...")
        
        for i, box in enumerate(boxes):
            # Coordinates are [x1, y1, x2, y2]
            xyxy = box.xyxy[0].cpu().numpy()
            conf = float(box.conf[0])
            
            # Crop bird for classification
            x1, y1, x2, y2 = map(int, xyxy)
            # Ensure within image bounds
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(img_w, x2), min(img_h, y2)
            
            if x2 <= x1 or y2 <= y1: continue
            
            crop = img[y1:y2, x1:x2]
            
            # 3. Run Classification (SwiftID)
            try:
                # YOLOv8 classification expects imgsz=224 by default
                cls_results = classifier.predict(source=crop, imgsz=224, verbose=False)
                if cls_results:
                    top1_idx = int(cls_results[0].probs.top1)
                    label = species_names.get(top1_idx, "Unknown Bird")
                else:
                    label = "Bird"
            except Exception as e:
                print(f"      ⚠️ Classification failed for bird {i}: {e}")
                label = "Bird"
            
            detections.append({
                "bbox": [float(x1), float(y1), float(x2), float(y2)],
                "confidence": conf,
                "label": label,
                "class_id": 0 # Not critical for pre-run
            })
            
            # Update summary
            species_summary[label] = species_summary.get(label, 0) + 1
        
        # 4. Create annotated image
        annotated_img = img.copy()
        for det in detections:
            x1, y1, x2, y2 = map(int, det["bbox"])
            label = det["label"]
            conf = det["confidence"]
            
            # Draw box (bright green)
            cv2.rectangle(annotated_img, (x1, y1), (x2, y2), (0, 255, 0), 4)
            
            # Draw label
            label_text = f"{label} {conf:.2f}"
            (tw, th), _ = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.8, 2)
            cv2.rectangle(annotated_img, (x1, y1-th-10), (x1+tw+10, y1), (0, 255, 0), -1)
            cv2.putText(annotated_img, label_text, (x1+5, y1-7), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

        # Save annotated image as file
        annotated_path = annotated_dir / filename
        cv2.imwrite(str(annotated_path), annotated_img)
        
        # Convert to small base64 for JSON (resized to 800px width for efficiency)
        scale = 800 / img_w
        small_annotated = cv2.resize(annotated_img, (0, 0), fx=scale, fy=scale)
        _, buffer = cv2.imencode(".jpg", small_annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        base64_img = base64.b64encode(buffer).decode("utf-8")
        
        results.append({
            "filename": filename,
            "bird_count": len(detections),
            "detections": detections,
            "species_summary": species_summary,
            "inference_time": time.time() - start_time,
            "annotated_image_base64": base64_img,
            "sahi_tiles": 1,
            "annotated_url": f"/static/examples/annotated/{filename}"
        })
        
        print(f"    ✅ Complete: {len(detections)} birds found in {time.time() - start_time:.2f}s")

    # Save JSON output
    with open(output_json, "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"\n✨ Successfully generated {len(results)} real pre-run results.")
    print(f"📁 JSON: {output_json}")
    print(f"📁 Annotated images: {annotated_dir}")

if __name__ == "__main__":
    generate_vision_real_prerun()
