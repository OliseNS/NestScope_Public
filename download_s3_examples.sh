#!/bin/bash
# Download random images from S3 bucket for NestVision examples

BUCKET_URL="https://twi-aviandata.s3.amazonaws.com"
PREFIX="HighResolutionImages/"
OUTPUT_DIR="cv_tools/images/examples"
NUM_IMAGES=10

echo "Fetching image list from S3 bucket..."

# Clear existing examples
rm -f "$OUTPUT_DIR"/*

# Create a temp file for storing all keys
TEMP_KEYS=$(mktemp)

# Fetch multiple pages to get more images
CONTINUATION_TOKEN=""

for page in {1..10}; do
    echo "Fetching page $page..."

    if [ -z "$CONTINUATION_TOKEN" ]; then
        RESPONSE=$(curl -s "${BUCKET_URL}/?list-type=2&prefix=${PREFIX}&max-keys=100")
    else
        # URL encode the continuation token
        ENCODED_TOKEN=$(printf %s "$CONTINUATION_TOKEN" | jq -sRr @uri)
        RESPONSE=$(curl -s "${BUCKET_URL}/?list-type=2&prefix=${PREFIX}&max-keys=100&continuation-token=${ENCODED_TOKEN}")
    fi

    # Extract image keys using proper XML parsing (grep with perl regex)
    # Match <Key>...</Key> and filter for JPG files
    echo "$RESPONSE" | grep -oP '<Key>\K[^<]+' | grep -iE '\.(jpe?g)$' >> "$TEMP_KEYS"

    # Check if there are more results
    if ! echo "$RESPONSE" | grep -q '<IsTruncated>true</IsTruncated>'; then
        echo "Reached end of bucket listing"
        break
    fi

    # Get continuation token for next page
    CONTINUATION_TOKEN=$(echo "$RESPONSE" | grep -oP '<NextContinuationToken>\K[^<]+' | head -1)

    if [ -z "$CONTINUATION_TOKEN" ]; then
        break
    fi
done

TOTAL_IMAGES=$(wc -l < "$TEMP_KEYS")
echo "Found $TOTAL_IMAGES images in bucket"

if [ "$TOTAL_IMAGES" -eq 0 ]; then
    echo "No images found!"
    rm "$TEMP_KEYS"
    exit 1
fi

# Shuffle and select random images
shuf -n "$NUM_IMAGES" "$TEMP_KEYS" > "${TEMP_KEYS}.selected"

echo "Downloading $NUM_IMAGES random images..."

# Download selected images
idx=1
while IFS= read -r key; do
    echo "[$idx/$NUM_IMAGES] Downloading: $key"

    # URL encode the key (handle spaces and special characters)
    encoded_key=$(printf %s "$key" | jq -sRr @uri)
    output_file="$OUTPUT_DIR/example_${idx}.jpg"

    # Download with retry
    for attempt in {1..3}; do
        curl -s -f -o "$output_file" "${BUCKET_URL}/${encoded_key}"
        if [ $? -eq 0 ] && [ -f "$output_file" ]; then
            size=$(du -h "$output_file" | cut -f1)
            echo "  ✓ Downloaded example_${idx}.jpg ($size)"
            break
        else
            echo "  ✗ Attempt $attempt failed, retrying..."
            sleep 1
        fi
    done

    if [ ! -f "$output_file" ] || [ $(stat -c%s "$output_file") -lt 10000 ]; then
        echo "  ✗ Failed to download valid image, skipping"
        rm -f "$output_file"
    else
        ((idx++))
    fi

    # Stop if we've downloaded enough
    if [ $idx -gt "$NUM_IMAGES" ]; then
        break
    fi
done < "${TEMP_KEYS}.selected"

# Clean up temp files
rm "$TEMP_KEYS" "${TEMP_KEYS}.selected"

DOWNLOADED=$((idx - 1))
echo ""
echo "✓ Successfully downloaded $DOWNLOADED images to $OUTPUT_DIR"
