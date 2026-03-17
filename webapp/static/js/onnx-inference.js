/**
 * Client-Side ONNX Bird Detection
 * Runs inference entirely in the browser using ONNX Runtime Web
 * Models are INT8 quantized for ~4x faster inference with ~70% smaller size
 */

class BirdDetector {
    constructor() {
        this.detectionSession = null;
        this.detectionInputName = null;
        this.detectionOutputName = null;
        this.classificationSession = null;
        this.classificationInputName = null;
        this.classificationOutputName = null;
        this.isLoading = false;
        this.isReady = false;

        // Species names will be automatically detected from model metadata
        this.speciesNames = {};

        // Bright colors for bounding boxes (highly visible)
        this.boxColor = [0, 255, 0];  // Bright green
    }

    /**
     * Load Swift and SwiftID models from server
     * @param {string} executionProvider - 'webgl', 'wasm', or 'webgpu'
     */
    async loadModels(executionProvider = 'webgl') {
        if (this.isLoading || this.isReady) return;

        this.isLoading = true;
        console.log(`Loading Swift and SwiftID models with ${executionProvider.toUpperCase()} backend...`);

        try {
            // Load ONNX Runtime Web
            if (typeof ort === 'undefined') {
                throw new Error('ONNX Runtime Web not loaded. Include: <script src="https://cdn.jsdelivr.net/npm/onnxruntime-web/dist/ort.min.js"></script>');
            }

            // Fetch server configuration for model paths
            console.log('Fetching model configuration from server...');
            const configResponse = await fetch('/config');
            if (!configResponse.ok) throw new Error('Failed to fetch server configuration');
            const config = await configResponse.json();

            const detectionModelPath = config.cv.model.startsWith('/') ? config.cv.model : `/${config.cv.model}`;
            const classificationModelPath = config.cv.classifier.startsWith('/') ? config.cv.classifier : `/${config.cv.classifier}`;

            // Configure execution provider
            const sessionOptions = {
                executionProviders: executionProvider === 'webgpu' ? ['webgpu', 'wasm'] :
                                   executionProvider === 'webgl' ? ['webgl', 'wasm'] : ['wasm']
            };

            console.log('Session options:', sessionOptions);

            // Load Swift detection model
            console.log(`Loading Swift detection model from: ${detectionModelPath}`);
            this.detectionSession = await ort.InferenceSession.create(detectionModelPath, sessionOptions);
            this.detectionInputName = this.detectionSession.inputNames[0];
            this.detectionOutputName = this.detectionSession.outputNames[0];
            console.log(`✓ Swift detection model loaded (input: ${this.detectionInputName}, output: ${this.detectionOutputName})`);

            // Load SwiftID classification model
            console.log(`Loading SwiftID classification model from: ${classificationModelPath}`);
            this.classificationSession = await ort.InferenceSession.create(classificationModelPath, sessionOptions);
            this.classificationInputName = this.classificationSession.inputNames[0];
            this.classificationOutputName = this.classificationSession.outputNames[0];
            console.log(`✓ SwiftID classification model loaded (input: ${this.classificationInputName}, output: ${this.classificationOutputName})`);

            // Primary source: Server configuration
            if (config.cv && config.cv.species_names && Object.keys(config.cv.species_names).length > 0) {
                this.speciesNames = config.cv.species_names;
                console.log(`✓ Using ${Object.keys(this.speciesNames).length} species names from server configuration`);
            } else {
                // Secondary source: Model metadata
                console.log('Species names not found in config, attempting metadata extraction...');
                const classificationNames = this.extractSpeciesNames(this.classificationSession);
                
                if (Object.keys(classificationNames).length > 0) {
                    this.speciesNames = classificationNames;
                    console.log('✓ Using species names extracted from classification model');
                } else {
                    console.log('No species names found in classification model, trying detection model...');
                    this.speciesNames = this.extractSpeciesNames(this.detectionSession);
                    
                    // Final fallback if still empty
                    if (Object.keys(this.speciesNames).length === 0) {
                        console.log('No species names found in any source, using default');
                        this.speciesNames = { 0: 'Bird' };
                    }
                }
            }

            this.isReady = true;
            this.isLoading = false;
            console.log(`✓ Swift and SwiftID models ready with ${executionProvider.toUpperCase()}`);

            return true;
        } catch (error) {
            console.error('Failed to load models:', error);
            this.isLoading = false;
            throw error;
        }
    }

    /**
     * Extract species names from ONNX model metadata
     * Ultralytics exports models with a 'names' key in custom metadata
     */
    extractSpeciesNames(session) {
        const speciesNames = {};
        const codeMap = {
            'AMOY': 'American Oystercatcher',
            'AWPE': 'American White Pelican',
            'BCNH': 'Black-crowned Night Heron',
            'BLSK': 'Black Skimmer',
            'BRPE': 'Brown Pelican',
            'CAEG': 'Cattle Egret',
            'CATE': 'Caspian Tern',
            'DCCO': 'Double-crested Cormorant',
            'FOTE': "Forster's Tern",
            'GBHE': 'Great Blue Heron',
            'GBTE': 'Gull-billed Tern',
            'GREG': 'Great Egret',
            'GRFL': 'Great/Snowy Egret',
            'LAGU': 'Laughing Gull',
            'LETE': 'Least Tern',
            'NECO': 'Neotropic Cormorant',
            'REEG': 'Reddish Egret',
            'ROSP': 'Roseate Spoonbill',
            'ROYT': 'Royal Tern',
            'SATE': 'Sandwich Tern',
            'SNEG': 'Snowy Egret',
            'SOTE': 'Sooty Tern',
            'TRHE': 'Tricolored Heron',
            'WFIB': 'White-faced Ibis',
            'WHIB': 'White Ibis'
        };

        // Hardcoded fallback for SwiftID classifier (classifier_swift.onnx)
        const swiftIdFallback = {
            0: 'AMOY', 1: 'AWPE', 2: 'BCNH', 3: 'BLSK', 4: 'BRPE', 
            5: 'CAEG', 6: 'CATE', 7: 'DCCO', 8: 'FOTE', 9: 'GBHE', 
            10: 'GBTE', 11: 'GREG', 12: 'GRFL', 13: 'LAGU', 14: 'LETE', 
            15: 'NECO', 16: 'REEG', 17: 'ROSP', 18: 'ROYT', 19: 'SATE', 
            20: 'SNEG', 21: 'SOTE', 22: 'TRHE', 23: 'WFIB', 24: 'WHIB'
        };

        try {
            if (!session) return speciesNames;

            // Try modelMetadata (standard ORT)
            let metadata = session.modelMetadata ? session.modelMetadata.customMetadataMap : null;
            
            // Fallback for some ORT versions where metadata is in handler
            if (!metadata && session.handler && session.handler.metadata) {
                metadata = session.handler.metadata;
            }

            if (metadata && metadata.names) {
                let namesStr = metadata.names;
                console.log('Raw metadata names found:', namesStr.substring(0, 100) + '...');

                // Clean up the string - find the content between first { and last }
                const startIdx = namesStr.indexOf('{');
                const endIdx = namesStr.lastIndexOf('}');
                if (startIdx !== -1 && endIdx !== -1) {
                    namesStr = namesStr.substring(startIdx, endIdx + 1);
                }

                // Fix Python-style dictionary format to valid JSON
                namesStr = namesStr.replace(/'/g, '"'); // Single to double quotes
                namesStr = namesStr.replace(/(\d+):/g, '"$1":'); // Quote numeric keys

                try {
                    const parsed = JSON.parse(namesStr);
                    for (const [key, value] of Object.entries(parsed)) {
                        // Map 4-letter codes to full names if available
                        speciesNames[key] = codeMap[value] || value;
                    }
                    if (Object.keys(speciesNames).length > 0) {
                        console.log(`✓ Automatically detected ${Object.keys(speciesNames).length} species from model metadata`);
                        return speciesNames;
                    }
                } catch (e) {
                    console.warn('JSON parse failed for metadata, trying regex...', e);
                    // Fallback: try to match key-value pairs manually if JSON.parse fails
                    // Match both "0": "AMOY" and 0: "AMOY" formats
                    const matches = namesStr.matchAll(/"?(\d+)"?:\s*["']([^"']+)["']/g);
                    let count = 0;
                    for (const match of matches) {
                        const code = match[2];
                        speciesNames[match[1]] = codeMap[code] || code;
                        count++;
                    }
                    if (count > 0) {
                        console.log(`✓ Automatically detected ${count} species using regex fallback`);
                        return speciesNames;
                    }
                }
            }

            // If this is the classification model and we still have no names, use hardcoded fallback
            // We identify classification model by its input/output names (usually 'images'/'output0' or similar)
            // but the safest check is the number of outputs if it matches known SwiftID
            if (session.outputNames && session.outputNames.length === 1) {
                console.log('Using hardcoded fallback species names for classification model');
                for (const [key, value] of Object.entries(swiftIdFallback)) {
                    speciesNames[key] = codeMap[value] || value;
                }
            }

        } catch (error) {
            console.error('Error extracting species names:', error);
        }
        return speciesNames;
    }

    /**
     * Preprocess image for detection (1024x1024)
     */
    preprocessDetection(imageData, targetSize = 1024) {
        const { width, height } = imageData;

        // Calculate scaling
        const scale = Math.min(targetSize / width, targetSize / height);
        const newWidth = Math.round(width * scale);
        const newHeight = Math.round(height * scale);

        // Create canvas for resizing
        const canvas = document.createElement('canvas');
        canvas.width = targetSize;
        canvas.height = targetSize;
        const ctx = canvas.getContext('2d');

        // Fill with gray background (114, 114, 114)
        ctx.fillStyle = 'rgb(114, 114, 114)';
        ctx.fillRect(0, 0, targetSize, targetSize);

        // Draw resized image (centered)
        const offsetX = (targetSize - newWidth) / 2;
        const offsetY = (targetSize - newHeight) / 2;

        // Get original image from ImageData
        const tempCanvas = document.createElement('canvas');
        tempCanvas.width = width;
        tempCanvas.height = height;
        const tempCtx = tempCanvas.getContext('2d');
        tempCtx.putImageData(imageData, 0, 0);

        ctx.drawImage(tempCanvas, offsetX, offsetY, newWidth, newHeight);

        // Get processed image data
        const processedData = ctx.getImageData(0, 0, targetSize, targetSize);

        // Convert to CHW format and normalize to [0, 1]
        const float32Data = new Float32Array(3 * targetSize * targetSize);
        for (let i = 0; i < targetSize * targetSize; i++) {
            float32Data[i] = processedData.data[i * 4] / 255.0;                          // R
            float32Data[targetSize * targetSize + i] = processedData.data[i * 4 + 1] / 255.0;     // G
            float32Data[2 * targetSize * targetSize + i] = processedData.data[i * 4 + 2] / 255.0; // B
        }

        return {
            tensor: new ort.Tensor('float32', float32Data, [1, 3, targetSize, targetSize]),
            scale: scale,
            offsetX: offsetX,
            offsetY: offsetY
        };
    }

    /**
     * Preprocess detection crop for classification (224x224)
     */
    preprocessClassification(imageData, bbox, targetSize = 224) {
        let [x1, y1, x2, y2] = bbox;
        const width = x2 - x1;
        const height = y2 - y1;

        // Create canvas for cropping and resizing
        const canvas = document.createElement('canvas');
        canvas.width = targetSize;
        canvas.height = targetSize;
        const ctx = canvas.getContext('2d');

        // Fill with gray background
        ctx.fillStyle = 'rgb(114, 114, 114)';
        ctx.fillRect(0, 0, targetSize, targetSize);

        // Extract crop from original image data
        const tempCanvas = document.createElement('canvas');
        tempCanvas.width = imageData.width;
        tempCanvas.height = imageData.height;
        const tempCtx = tempCanvas.getContext('2d');
        tempCtx.putImageData(imageData, 0, 0);

        // Draw crop centered in 224x224 box
        const scale = Math.min(targetSize / width, targetSize / height);
        const newWidth = width * scale;
        const newHeight = height * scale;
        const offsetX = (targetSize - newWidth) / 2;
        const offsetY = (targetSize - newHeight) / 2;

        ctx.drawImage(tempCanvas, x1, y1, width, height, offsetX, offsetY, newWidth, newHeight);

        // Get processed image data
        const processedData = ctx.getImageData(0, 0, targetSize, targetSize);

        // Convert to CHW format and normalize to [0, 1]
        const float32Data = new Float32Array(3 * targetSize * targetSize);
        for (let i = 0; i < targetSize * targetSize; i++) {
            float32Data[i] = processedData.data[i * 4] / 255.0;
            float32Data[targetSize * targetSize + i] = processedData.data[i * 4 + 1] / 255.0;
            float32Data[2 * targetSize * targetSize + i] = processedData.data[i * 4 + 2] / 255.0;
        }

        return new ort.Tensor('float32', float32Data, [1, 3, targetSize, targetSize]);
    }

    /**
     * Run classification inference (SwiftID) on a detection crop
     */
    async classify(imageData, bbox) {
        if (!this.classificationSession) return { label: 'Bird', confidence: 1.0 };

        console.log('Running SwiftID identification...');
        const tensor = this.preprocessClassification(imageData, bbox);
        const results = await this.classificationSession.run({ [this.classificationInputName]: tensor });
        const output = results[this.classificationOutputName].data;

        // Apply softmax or just find max index
        let maxIdx = 0;
        let maxVal = -Infinity;
        for (let i = 0; i < output.length; i++) {
            if (output[i] > maxVal) {
                maxVal = output[i];
                maxIdx = i;
            }
        }

        return {
            label: this.speciesNames[maxIdx] || 'Bird',
            confidence: maxVal, // Raw output from YOLO classifier is usually logits or probs
            class_id: maxIdx
        };
    }

    /**
     * Apply Non-Maximum Suppression to remove duplicate detections
     */
    nms(boxes, scores, iouThreshold = 0.45) {
        const indices = [];
        const areas = boxes.map(box => (box[2] - box[0]) * (box[3] - box[1]));

        // Sort by score descending
        const order = scores
            .map((score, idx) => ({ score, idx }))
            .sort((a, b) => b.score - a.score)
            .map(item => item.idx);

        while (order.length > 0) {
            const i = order.shift();
            indices.push(i);

            const box1 = boxes[i];
            const remaining = [];

            for (const j of order) {
                const box2 = boxes[j];

                // Calculate IoU
                const x1 = Math.max(box1[0], box2[0]);
                const y1 = Math.max(box1[1], box2[1]);
                const x2 = Math.min(box1[2], box2[2]);
                const y2 = Math.min(box1[3], box2[3]);

                const w = Math.max(0, x2 - x1);
                const h = Math.max(0, y2 - y1);
                const inter = w * h;

                const iou = inter / (areas[i] + areas[j] - inter);

                if (iou <= iouThreshold) {
                    remaining.push(j);
                }
            }

            order.length = 0;
            order.push(...remaining);
        }

        return indices;
    }

    /**
     * Run detection inference (Swift)
     */
    async detect(imageData, confThreshold = 0.25) {
        if (!this.isReady) {
            await this.loadModels();
        }

        console.log('Running Swift detection...');
        const startTime = performance.now();

        // Preprocess
        const { tensor, scale, offsetX, offsetY } = this.preprocessDetection(imageData);

        // Run detection with dynamic input name
        const results = await this.detectionSession.run({ [this.detectionInputName]: tensor });

        // Get output - Format: [1, num_detections, 6]
        // 6 values: [x, y, x/w, y/h, confidence, class_id]
        const outputTensor = results[this.detectionOutputName];
        const output = outputTensor.data;
        const dims = outputTensor.dims;
        const numDetections = dims[1];
        const valuesPerDetection = dims[2]; // Should be 6

        console.log(`Model output shape: [${dims.join(', ')}]`);

        // Parse detections
        const rawBoxes = [];
        const rawScores = [];
        const rawClasses = [];

        for (let i = 0; i < numDetections; i++) {
            const offset = i * valuesPerDetection;
            const confidence = output[offset + 4];

            if (confidence < confThreshold) continue;

            const x1 = output[offset];
            const y1 = output[offset + 1];
            const x2 = output[offset + 2];
            const y2 = output[offset + 3];
            const classId = output[offset + 5];

            // Check if coordinates are in xywh format (need conversion)
            let box_x1, box_y1, box_x2, box_y2;
            if (x2 < x1 || y2 < y1) {
                // xywh format (center, width, height)
                const cx = x1, cy = y1, w = x2, h = y2;
                box_x1 = cx - w / 2;
                box_y1 = cy - h / 2;
                box_x2 = cx + w / 2;
                box_y2 = cy + h / 2;
            } else {
                // xyxy format (already corners)
                box_x1 = x1;
                box_y1 = y1;
                box_x2 = x2;
                box_y2 = y2;
            }

            // Scale back to original image coordinates
            const orig_x1 = (box_x1 - offsetX) / scale;
            const orig_y1 = (box_y1 - offsetY) / scale;
            const orig_x2 = (box_x2 - offsetX) / scale;
            const orig_y2 = (box_y2 - offsetY) / scale;

            rawBoxes.push([
                Math.max(0, orig_x1),
                Math.max(0, orig_y1),
                Math.min(imageData.width, orig_x2),
                Math.min(imageData.height, orig_y2)
            ]);
            rawScores.push(confidence);
            rawClasses.push(classId);
        }

        console.log(`Raw detections before NMS: ${rawBoxes.length}`);

        // Apply NMS to remove duplicate detections
        const keepIndices = this.nms(rawBoxes, rawScores, 0.45);

        console.log(`Detections after NMS: ${keepIndices.length}`);

        // Build final detections
        const detections = keepIndices.map(idx => ({
            bbox: rawBoxes[idx],
            confidence: rawScores[idx],
            class_id: rawClasses[idx]
        }));

        const inferenceTime = performance.now() - startTime;
        console.log(`✓ Detection complete: ${detections.length} birds in ${inferenceTime.toFixed(0)}ms`);

        return { detections, inferenceTime };
    }


    /**
     * Draw detections on canvas
     */
    drawDetections(canvas, detections) {
        const ctx = canvas.getContext('2d');
        ctx.font = 'bold 16px sans-serif';
        const color = this.boxColor;

        for (const detection of detections) {
            const [x1, y1, x2, y2] = detection.bbox;
            const label = detection.label || 'Bird';

            // Draw white outline for visibility
            ctx.lineWidth = 6;
            ctx.strokeStyle = 'white';
            ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

            // Draw bright green bounding box
            ctx.lineWidth = 4;
            ctx.strokeStyle = `rgb(${color[0]}, ${color[1]}, ${color[2]})`;
            ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);

            // Draw label background with shadow for visibility
            const textWidth = ctx.measureText(label).width;

            // White shadow for label
            ctx.fillStyle = 'rgba(255, 255, 255, 0.9)';
            ctx.fillRect(x1 - 2, y1 - 24, textWidth + 14, 26);

            // Green label background
            ctx.fillStyle = `rgba(${color[0]}, ${color[1]}, ${color[2]}, 0.9)`;
            ctx.fillRect(x1, y1 - 22, textWidth + 10, 22);

            // Draw label text with shadow for readability
            ctx.strokeStyle = 'black';
            ctx.lineWidth = 3;
            ctx.strokeText(label, x1 + 5, y1 - 6);
            ctx.fillStyle = 'white';
            ctx.fillText(label, x1 + 5, y1 - 6);
        }
    }

    /**
     * Generate tiles for SAHI (Slicing Aided Hyper Inference)
     * Splits image into overlapping tiles for better detection on large images
     */
    generateTiles(width, height, tileSize = 1024, overlap = 0.2) {
        const tiles = [];
        const stride = Math.round(tileSize * (1 - overlap));

        for (let y = 0; y < height; y += stride) {
            for (let x = 0; x < width; x += stride) {
                const x1 = x;
                const y1 = y;
                const x2 = Math.min(x + tileSize, width);
                const y2 = Math.min(y + tileSize, height);

                // Only add tiles that have meaningful size
                if (x2 - x1 >= tileSize / 2 && y2 - y1 >= tileSize / 2) {
                    tiles.push({ x1, y1, x2, y2 });
                }
            }
        }

        return tiles;
    }

    /**
     * Extract tile from image data
     */
    extractTile(imageData, tile) {
        const { x1, y1, x2, y2 } = tile;
        const tileWidth = x2 - x1;
        const tileHeight = y2 - y1;

        const canvas = document.createElement('canvas');
        canvas.width = tileWidth;
        canvas.height = tileHeight;
        const ctx = canvas.getContext('2d');

        // Create temp canvas with full image
        const tempCanvas = document.createElement('canvas');
        tempCanvas.width = imageData.width;
        tempCanvas.height = imageData.height;
        const tempCtx = tempCanvas.getContext('2d');
        tempCtx.putImageData(imageData, 0, 0);

        // Extract tile region
        ctx.drawImage(tempCanvas, x1, y1, tileWidth, tileHeight, 0, 0, tileWidth, tileHeight);

        return ctx.getImageData(0, 0, tileWidth, tileHeight);
    }

    /**
     * Run inference with SAHI mode (tiled detection for large images)
     */
    async inferSAHI(imageElement, confThreshold = 0.25, tileSize = 1024, overlap = 0.2) {
        const totalStart = performance.now();
        console.log('Running SAHI inference...');

        // Get image data
        const canvas = document.createElement('canvas');
        canvas.width = imageElement.naturalWidth || imageElement.width;
        canvas.height = imageElement.naturalHeight || imageElement.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(imageElement, 0, 0);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);

        // Generate tiles
        const tiles = this.generateTiles(imageData.width, imageData.height, tileSize, overlap);
        console.log(`Generated ${tiles.length} tiles (${tileSize}x${tileSize} with ${overlap*100}% overlap)`);

        // Process each tile
        const allDetections = [];
        for (let i = 0; i < tiles.length; i++) {
            const tile = tiles[i];
            console.log(`Processing tile ${i + 1}/${tiles.length}: [${tile.x1}, ${tile.y1}, ${tile.x2}, ${tile.y2}]`);

            // Extract tile
            const tileData = this.extractTile(imageData, tile);

            // Run detection on tile
            const { detections } = await this.detect(tileData, confThreshold);

            // Adjust detection coordinates to full image space
            for (const detection of detections) {
                detection.bbox[0] += tile.x1;
                detection.bbox[1] += tile.y1;
                detection.bbox[2] += tile.x1;
                detection.bbox[3] += tile.y1;
                allDetections.push(detection);
            }
        }

        console.log(`Total detections from all tiles: ${allDetections.length}`);

        // Apply global NMS to remove duplicates across tiles
        const boxes = allDetections.map(d => d.bbox);
        const scores = allDetections.map(d => d.confidence);
        const keepIndices = this.nms(boxes, scores, 0.45);

        let detections = keepIndices.map(idx => allDetections[idx]);
        console.log(`Detections after global NMS: ${detections.length}`);

        // Run classification on each detection
        const speciesSummary = {};
        for (const detection of detections) {
            const { label } = await this.classify(imageData, detection.bbox);
            detection.label = label;
            speciesSummary[label] = (speciesSummary[label] || 0) + 1;
        }

        // Draw results
        this.drawDetections(canvas, detections);

        // Get annotated image
        const annotatedImage = canvas.toDataURL('image/jpeg', 0.95);

        const totalTime = performance.now() - totalStart;

        return {
            bird_count: detections.length,
            detections: detections,
            species_summary: speciesSummary,
            annotated_image_base64: annotatedImage.split(',')[1],
            inference_time: totalTime / 1000,
            message: detections.length === 0 ? 'No birds detected' :
                     detections.length === 1 ? 'Detected 1 bird!' :
                     `Detected ${detections.length} birds!`,
            sahi_tiles: tiles.length
        };
    }

    /**
     * Run full inference pipeline
     */
    async infer(imageElement, confThreshold = 0.25, useSAHI = false) {
        // Use SAHI mode if enabled
        if (useSAHI) {
            return await this.inferSAHI(imageElement, confThreshold);
        }

        const totalStart = performance.now();

        // Get image data
        const canvas = document.createElement('canvas');
        canvas.width = imageElement.naturalWidth || imageElement.width;
        canvas.height = imageElement.naturalHeight || imageElement.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(imageElement, 0, 0);
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);

        // Run detection
        const { detections, inferenceTime: detectTime } = await this.detect(imageData, confThreshold);

        // Run classification on each detection
        const speciesSummary = {};
        for (const detection of detections) {
            const { label } = await this.classify(imageData, detection.bbox);
            detection.label = label;
            speciesSummary[label] = (speciesSummary[label] || 0) + 1;
        }

        // Draw results
        this.drawDetections(canvas, detections);

        // Get annotated image
        const annotatedImage = canvas.toDataURL('image/jpeg', 0.95);

        const totalTime = performance.now() - totalStart;

        return {
            bird_count: detections.length,
            detections: detections,
            species_summary: speciesSummary,
            annotated_image_base64: annotatedImage.split(',')[1], // Remove data:image/jpeg;base64,
            inference_time: totalTime / 1000, // Convert to seconds
            message: detections.length === 0 ? 'No birds detected' :
                     detections.length === 1 ? 'Detected 1 bird!' :
                     `Detected ${detections.length} birds!`
        };
    }
}

// Export for use in other scripts
window.BirdDetector = BirdDetector;
