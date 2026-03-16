#!/usr/bin/env python3
"""
Download random images from S3 bucket for NestVision examples
"""
import boto3
import random
import os
from pathlib import Path
from botocore import UNSIGNED
from botocore.config import Config

# S3 bucket configuration
BUCKET_NAME = "twi-aviandata"
PREFIX = "HighResolutionImages/"
NUM_IMAGES = 10

# Output directory
OUTPUT_DIR = Path(__file__).parent / "cv_tools" / "images" / "examples"

def download_random_images():
    """Download random images from S3 bucket"""
    print(f"Connecting to S3 bucket: {BUCKET_NAME}")

    # Create S3 client without credentials (public bucket)
    s3 = boto3.client('s3', config=Config(signature_version=UNSIGNED))

    # List all objects in the bucket
    print(f"Listing objects in {PREFIX}...")
    paginator = s3.get_paginator('list_objects_v2')
    pages = paginator.paginate(Bucket=BUCKET_NAME, Prefix=PREFIX)

    all_images = []
    for page in pages:
        if 'Contents' in page:
            for obj in page['Contents']:
                key = obj['Key']
                # Filter for image files
                if key.lower().endswith(('.jpg', '.jpeg', '.png')):
                    all_images.append(key)

    print(f"Found {len(all_images)} images in bucket")

    if len(all_images) == 0:
        print("No images found in bucket!")
        return

    # Select random images
    num_to_download = min(NUM_IMAGES, len(all_images))
    selected_images = random.sample(all_images, num_to_download)

    print(f"Selected {num_to_download} random images")

    # Clear existing examples
    if OUTPUT_DIR.exists():
        print(f"Clearing existing examples in {OUTPUT_DIR}")
        for old_file in OUTPUT_DIR.glob("*"):
            if old_file.is_file():
                old_file.unlink()
    else:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Download selected images
    for idx, image_key in enumerate(selected_images, 1):
        filename = f"example_{idx}.jpg"
        output_path = OUTPUT_DIR / filename

        print(f"Downloading {idx}/{num_to_download}: {image_key} -> {filename}")

        try:
            s3.download_file(BUCKET_NAME, image_key, str(output_path))
            file_size = output_path.stat().st_size / 1024 / 1024
            print(f"  ✓ Downloaded {filename} ({file_size:.2f} MB)")
        except Exception as e:
            print(f"  ✗ Failed to download {image_key}: {e}")

    print(f"\n✓ Successfully downloaded {num_to_download} images to {OUTPUT_DIR}")

if __name__ == "__main__":
    download_random_images()
