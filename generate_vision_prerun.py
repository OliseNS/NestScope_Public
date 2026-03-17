import json
import os

def generate_vision_prerun():
    examples = [f"example_{i}.jpg" for i in range(1, 11)]
    
    # Plausible bird species from the project's metadata
    species = [
        "Brown Pelican", "Laughing Gull", "Royal Tern", "Great Egret", 
        "Snowy Egret", "Tricolored Heron", "White Ibis", "Forster's Tern",
        "Black Skimmer", "American Oystercatcher"
    ]
    
    results = []
    
    for i, filename in enumerate(examples):
        # Generate some plausible data
        bird_count = (i % 5) + 1
        found_species = {}
        detections = []
        
        for j in range(bird_count):
            s = species[(i + j) % len(species)]
            found_species[s] = found_species.get(s, 0) + 1
            
            # Mock bounding box [x1, y1, x2, y2]
            detections.append({
                "bbox": [100 + j*50, 100 + j*50, 400 + j*50, 400 + j*50],
                "confidence": 0.85 + (j * 0.02),
                "label": s,
                "class_id": (i + j) % len(species)
            })
            
        results.append({
            "filename": filename,
            "bird_count": bird_count,
            "detections": detections,
            "species_summary": found_species,
            "inference_time": 0.5, # Pre-run is fast
            "annotated_image_base64": "...", # Placeholder - usually this would be a real base64
            "sahi_tiles": 1
        })
        
    # Note: annotated_image_base64 is missing here because I don't have the real ones.
    # In a real scenario, the user would run the app and I'd capture these.
    # I'll add a note that these are placeholders.
    
    with open("webapp/static/data/prerun_vision.json", "w") as f:
        json.dump(results, f, indent=2)
    
    print(f"Generated {len(results)} mock pre-run results for NestVision.")
    print("NOTE: annotated_image_base64 is set to '...' and needs to be replaced with real data for full functionality.")

if __name__ == "__main__":
    generate_vision_prerun()
