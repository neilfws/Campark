import os
import cv2
from pathlib import Path
from PIL import Image
from megadetector.detection.run_detector import load_detector

# --- CONFIGURATION ---
# e.g. ROOT_VIDEO_DIR = Path("/Users/username/Pictures/Photos/campark").resolve()
ROOT_VIDEO_DIR = Path("/FULL/PATH/TO/VIDEO/FILES").resolve()
OUTPUT_SUBFOLDER_NAME = "frames"      # Created inside each video's parent folder
SAMPLE_EVERY_N_SECONDS = 1.0                     # Check 1 frame per second of video
CONFIDENCE_THRESHOLD = 0.25                      # MegaDetector recommends 0.20 - 0.25

# Banner Cropping (in pixels — adjust to match your trail cam's resolution)
CROP_TOP_PX = 0                                 # Set to 0 if your camera has no top banner
CROP_BOTTOM_PX = 60                              # Set to 0 if your camera has no bottom banner

# MegaDetector Category IDs: '1' = Animal, '2' = Person, '3' = Vehicle
TARGET_CATEGORIES = ['1']                        # Keep animals only
CATEGORY_LABELS = {'1': 'Animal', '2': 'Person', '3': 'Vehicle'}
CATEGORY_COLORS = {                              # BGR colors for OpenCV
    '1': (0, 255, 0),    # Bright Green for animals
    '2': (255, 165, 0),  # Blue-ish for people
    '3': (0, 165, 255)   # Orange for vehicles
}

VIDEO_EXTENSIONS = {'.mp4', '.avi', '.mov', '.mkv', '.mpg', '.mpeg', '.wmv', '.3gp'}
# ---------------------

if not ROOT_VIDEO_DIR.exists():
    raise FileNotFoundError(f"Input directory does not exist: {ROOT_VIDEO_DIR}")

print(f"Scanning directory tree starting at:\n  {ROOT_VIDEO_DIR}\n")

video_files = []
dir_count = 0

for current_root, subdirs, files in os.walk(ROOT_VIDEO_DIR, followlinks=True):
    subdirs[:] = [d for d in subdirs if d != OUTPUT_SUBFOLDER_NAME]
    dir_count += 1
    
    for filename in files:
        file_path = Path(current_root) / filename
        if file_path.suffix.lower() in VIDEO_EXTENSIONS:
            video_files.append(file_path)

print(f"Traversed {dir_count} folder(s) and found {len(video_files)} video(s).\n")

if not video_files:
    print("No matching videos found.")
    exit()

print("Loading MegaDetector V5a model...")
detector = load_detector('MDV5A')

for video_path in sorted(video_files):
    video_name = video_path.stem
    local_output_dir = video_path.parent / OUTPUT_SUBFOLDER_NAME
    
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frame_interval = max(1, int(fps * SAMPLE_EVERY_N_SECONDS))
    
    frame_idx = 0
    saved_for_video = 0
    
    print(f"Scanning: {video_path.relative_to(ROOT_VIDEO_DIR)}...")

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_interval == 0:
            height, width, _ = frame.shape
            
            # 1. Crop out top and bottom timestamp banners
            cropped_frame = frame[CROP_TOP_PX : height - CROP_BOTTOM_PX, 0 : width]
            crop_h, crop_w, _ = cropped_frame.shape
            
            # 2. Convert BGR (OpenCV) to RGB (PIL) for MegaDetector
            rgb_frame = cv2.cvtColor(cropped_frame, cv2.COLOR_BGR2RGB)
            pil_image = Image.fromarray(rgb_frame)
            
            # 3. Run AI inference
            result = detector.generate_detections_one_image(pil_image)
            
            # 4. Filter detections by category and confidence
            valid_detections = [
                d for d in result.get('detections', [])
                if d['category'] in TARGET_CATEGORIES and d['conf'] >= CONFIDENCE_THRESHOLD
            ]
            
            # 5. Draw bounding boxes & save if an animal is confirmed
            if valid_detections:
                local_output_dir.mkdir(parents=True, exist_ok=True)
                annotated_frame = cropped_frame.copy()
                
                for det in valid_detections:
                    cat_id = det['category']
                    conf = det['conf']
                    # MegaDetector bbox format: [x_min, y_min, box_width, box_height] (normalized 0-1)
                    x_min_norm, y_min_norm, box_w_norm, box_h_norm = det['bbox']
                    
                    x1 = int(x_min_norm * crop_w)
                    y1 = int(y_min_norm * crop_h)
                    x2 = int((x_min_norm + box_w_norm) * crop_w)
                    y2 = int((y_min_norm + box_h_norm) * crop_h)
                    
                    color = CATEGORY_COLORS.get(cat_id, (0, 255, 0))
                    label = f"{CATEGORY_LABELS.get(cat_id, 'Object')} {conf:.2f}"
                    
                    # Draw bounding box rectangle
                    cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, thickness=2)
                    
                    # Draw filled background for readable label text
                    (text_w, text_h), baseline = cv2.getTextSize(
                        label, cv2.FONT_HERSHEY_SIMPLEX, fontScale=0.6, thickness=2
                    )
                    label_y1 = max(0, y1 - text_h - 8)
                    cv2.rectangle(
                        annotated_frame,
                        (x1, label_y1),
                        (x1 + text_w + 6, y1),
                        color,
                        thickness=-1
                    )
                    cv2.putText(
                        annotated_frame,
                        label,
                        (x1 + 3, max(text_h + 2, y1 - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        fontScale=0.6,
                        color=(0, 0, 0),  # Black text on bright green box
                        thickness=2
                    )
                
                top_conf = max(d['conf'] for d in valid_detections)
                out_filename = f"{video_name}_frame{frame_idx:05d}_conf{top_conf:.2f}.jpg"
                out_path = local_output_dir / out_filename
                
                cv2.imwrite(str(out_path), annotated_frame)
                saved_for_video += 1

        frame_idx += 1

    cap.release()
    
    if saved_for_video == 0:
        print("  -> Empty/false trigger (0 frames saved).")
    else:
        print(f"  -> Saved {saved_for_video} frame(s) to {local_output_dir}")

print("\nBatch processing complete.")
