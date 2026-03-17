import os
from pathlib import Path

def test_examples_path():
    base_dir = Path(__file__).parent
    webapp_dir = base_dir / "webapp" / "static" / "examples"
    cv_tools_dir = base_dir / "cv_tools" / "images"
    
    print(f"Base dir: {base_dir}")
    print(f"Webapp examples dir: {webapp_dir} (exists: {webapp_dir.exists()})")
    print(f"CV tools images dir: {cv_tools_dir} (exists: {cv_tools_dir.exists()})")
    
    if webapp_dir.exists():
        files = list(webapp_dir.glob("*"))
        print(f"Found {len(files)} files in webapp examples")
        for f in files[:5]:
            print(f" - {f.name}")

if __name__ == "__main__":
    test_examples_path()
