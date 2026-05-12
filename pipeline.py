#!/usr/bin/env python3
"""
End-to-end pipeline for extracting dialysis machine readings from screen recordings.

Usage:
    python pipeline.py <video_file> [--output-dir OUTPUT] [--interval 1.0]

This pipeline:
1. Extracts frames at regular intervals (default: 1 second)
2. Crops the reading value boxes from each frame
3. Runs OCR on the cropped regions
4. Parses extracted text into structured readings
5. Outputs JSON files with confidence scores
"""

import json
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
from paddleocr import PaddleOCR
from PIL import Image

# Initialize Paddle OCR
OCR = PaddleOCR(use_angle_cls=True, lang='en', show_log=False)

# ============================================================================
# Configuration for Fresenius 4008 S
# ============================================================================

# These coordinates are for the 675x1200 sample thumbnail
# They target the reading value boxes on the right side of the screen
READING_BOXES = {
    "uf_volume_ml": (515, 320, 582, 356),
    "uf_time_left": (515, 365, 582, 402),
    "uf_rate_ml_h": (515, 410, 582, 447),
    "uf_goal_ml": (515, 455, 582, 493),
    "effective_blood_flow_ml_min": (515, 500, 582, 538),
    "cumulative_blood_volume_l": (515, 545, 582, 582),
}

READING_METADATA = {
    "uf_volume_ml": {"unit": "ml", "type": "number"},
    "uf_time_left": {"unit": "h:min", "type": "time"},
    "uf_rate_ml_h": {"unit": "ml/h", "type": "number"},
    "uf_goal_ml": {"unit": "ml", "type": "number"},
    "effective_blood_flow_ml_min": {"unit": "ml/min", "type": "number"},
    "cumulative_blood_volume_l": {"unit": "l", "type": "number"},
}

# ============================================================================
# Data Classes
# ============================================================================


@dataclass
class Reading:
    """A single extracted reading with confidence score."""

    value: Optional[str]
    unit: str
    confidence: float
    ocr_raw: Optional[str] = None


@dataclass
class FrameReading:
    """All readings extracted from a single frame."""

    timestamp_seconds: float
    frame_number: int
    readings: dict  # name -> Reading
    session_state: Optional[str] = None
    notes: list = None

    def __post_init__(self):
        if self.notes is None:
            self.notes = []

    def to_dict(self):
        """Convert to dictionary suitable for JSON serialization."""
        return {
            "timestamp_seconds": self.timestamp_seconds,
            "frame_number": self.frame_number,
            "session_state": self.session_state,
            "readings": {
                name: {
                    "value": reading.value,
                    "unit": reading.unit,
                    "confidence": reading.confidence,
                }
                for name, reading in self.readings.items()
            },
            "notes": self.notes,
        }


# ============================================================================
# Video and Frame Processing
# ============================================================================


def extract_frames(
    video_path: Path, interval_seconds: float = 1.0, max_frames: Optional[int] = None
) -> list[tuple[float, np.ndarray]]:
    """
    Extract frames from video at regular intervals.

    Returns:
        List of (timestamp, frame) tuples where frame is numpy array (BGR)
    """
    print(f"Opening video: {video_path}")
    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(f"Failed to open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_seconds = total_frames / fps if fps > 0 else 0

    print(f"  Duration: {duration_seconds:.1f}s, FPS: {fps:.1f}, Total frames: {total_frames}")

    frames = []
    frame_count = 0
    target_frame_number = 0
    extracted_count = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Extract frame at target intervals
        if frame_count >= target_frame_number:
            timestamp = frame_count / fps
            frames.append((timestamp, frame))
            extracted_count += 1
            target_frame_number = int((extracted_count + 1) * fps * interval_seconds)

            if max_frames and extracted_count >= max_frames:
                break

        frame_count += 1

    cap.release()
    print(f"  Extracted {extracted_count} frames")
    return frames


# ============================================================================
# Image Cropping and OCR
# ============================================================================


def crop_reading_box(frame: np.ndarray, box: tuple) -> Image.Image:
    """
    Crop a reading box from frame and upscale for better OCR.

    Args:
        frame: OpenCV frame (BGR)
        box: (x1, y1, x2, y2) coordinates

    Returns:
        PIL Image upscaled 4x
    """
    x1, y1, x2, y2 = box

    # Handle image size normalization
    # If frame is smaller than expected, scale the coordinates
    h, w = frame.shape[:2]
    if w < 600:  # Likely thumbnail/small frame
        scale = 675 / w  # Expected width is 675
        x1, y1, x2, y2 = int(x1 / scale), int(y1 / scale), int(x2 / scale), int(y2 / scale)

    # Crop from BGR frame
    crop = frame[y1:y2, x1:x2]

    # Convert BGR to RGB for PIL
    crop_rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)

    # Convert to PIL Image
    pil_image = Image.fromarray(crop_rgb)

    # Upscale for better OCR
    new_w = pil_image.width * 4
    new_h = pil_image.height * 4
    pil_image = pil_image.resize((new_w, new_h), Image.Resampling.LANCZOS)

    return pil_image


def run_ocr_on_image(image_path: Path) -> Optional[str]:
    """
    Run Paddle OCR on an image.

    Returns:
        Tab-delimited OCR output lines or None if OCR failed
    """
    try:
        results = OCR.ocr(str(image_path), cls=True)

        lines = []
        for result in results[0] if results else []:
            bbox, (text, confidence) = result
            text = text.strip()
            if not text:
                continue

            # bbox is [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
            xs = [point[0] for point in bbox]
            ys = [point[1] for point in bbox]
            x = min(xs)
            y = min(ys)
            w = max(xs) - x
            h = max(ys) - y

            text = text.replace("\t", " ").replace("\n", " ")
            lines.append(f"{x:.0f}\t{y:.0f}\t{w:.0f}\t{h:.0f}\t{confidence:.3f}\t{text}")

        return "\n".join(lines) if lines else None
    except Exception as e:
        print(f"    OCR error: {e}", file=sys.stderr)
        return None


def parse_ocr_output(ocr_text: str, reading_name: str) -> tuple[Optional[str], float]:
    """
    Parse OCR output and extract numeric/time value with confidence.

    Returns:
        (extracted_value, confidence_score)
    """
    if not ocr_text:
        return None, 0.0

    # Split OCR output into lines (one text region per line)
    lines = ocr_text.strip().split("\n")

    # For now, take the most confident text region
    best_match = None
    best_confidence = 0.0

    for line in lines:
        parts = line.split("\t")
        if len(parts) >= 6:
            try:
                confidence = float(parts[4])
                text = parts[5]

                # Filter out noise (very short texts, special chars only, etc)
                if len(text.strip()) > 0 and confidence > best_confidence:
                    best_match = text.strip()
                    best_confidence = confidence
            except (ValueError, IndexError):
                continue

    return best_match, best_confidence if best_match else 0.0


# ============================================================================
# Reading Extraction and Validation
# ============================================================================


def extract_readings_from_frame(frame: np.ndarray, timestamp: float, frame_num: int) -> FrameReading:
    """
    Extract all readings from a single frame.
    """
    readings = {}

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        for reading_name, box in READING_BOXES.items():
            # Crop the reading box
            crop = crop_reading_box(frame, box)

            # Save temporarily for OCR
            crop_path = tmpdir / f"{reading_name}.png"
            crop.save(crop_path)

            # Run OCR
            ocr_output = run_ocr_on_image(crop_path)

            # Parse OCR result
            value, confidence = parse_ocr_output(ocr_output, reading_name)

            # Validate and normalize the value
            normalized_value = validate_and_normalize_reading(reading_name, value, confidence)

            readings[reading_name] = Reading(
                value=normalized_value,
                unit=READING_METADATA[reading_name]["unit"],
                confidence=confidence,
                ocr_raw=value,
            )

    return FrameReading(
        timestamp_seconds=timestamp, frame_number=frame_num, readings=readings
    )


def validate_and_normalize_reading(
    reading_name: str, raw_value: Optional[str], confidence: float
) -> Optional[str]:
    """
    Validate and normalize extracted readings based on their type.
    """
    if not raw_value:
        return None

    reading_type = READING_METADATA[reading_name]["type"]

    try:
        if reading_type == "number":
            # Extract numeric value (handle units, commas, etc.)
            value_str = "".join(c for c in raw_value if c.isdigit() or c == ".")
            if value_str:
                float(value_str)  # Validate it's a number
                return value_str
        elif reading_type == "time":
            # Normalize time format (HH:MM or H:MM)
            # Extract digits and colons
            time_str = "".join(c for c in raw_value if c.isdigit() or c == ":")
            if ":" in time_str:
                return time_str
    except ValueError:
        pass

    return None


# ============================================================================
# Main Pipeline
# ============================================================================


def process_video(
    video_path: Path, output_dir: Optional[Path] = None, interval_seconds: float = 1.0
) -> dict:
    """
    Process a single video file end-to-end.

    Returns:
        Summary dict with stats and output paths
    """
    video_path = Path(video_path)

    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    # Setup output directory
    if output_dir is None:
        output_dir = video_path.parent / f"{video_path.stem}_extraction"
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True, parents=True)

    print(f"\n{'='*70}")
    print(f"Processing: {video_path.name}")
    print(f"Output: {output_dir}")
    print(f"{'='*70}")

    # Extract frames
    print("\n1. Extracting frames...")
    frames = extract_frames(video_path, interval_seconds=interval_seconds)

    if not frames:
        raise RuntimeError("No frames extracted from video")

    # Extract readings from each frame
    print("\n2. Extracting readings from frames...")
    all_readings = []
    for i, (timestamp, frame) in enumerate(frames):
        print(f"  Frame {i+1}/{len(frames)} (t={timestamp:.1f}s)...", end=" ")
        try:
            frame_reading = extract_readings_from_frame(frame, timestamp, i)
            all_readings.append(frame_reading)
            print("✓")
        except Exception as e:
            print(f"✗ ({e})")

    # Write output JSON
    print("\n3. Writing results...")
    output_json = output_dir / "readings.json"

    output_data = {
        "source_video": str(video_path),
        "extraction_timestamp": datetime.now().isoformat(),
        "machine": {
            "vendor_family": "Fresenius",
            "model": "4008 S",
        },
        "frames": [r.to_dict() for r in all_readings],
        "summary": {
            "total_frames": len(all_readings),
            "extraction_interval_seconds": interval_seconds,
            "duration_seconds": frames[-1][0] if frames else 0,
        },
    }

    with open(output_json, "w") as f:
        json.dump(output_data, f, indent=2)

    print(f"  → {output_json}")

    return {
        "video": str(video_path),
        "output_dir": str(output_dir),
        "output_json": str(output_json),
        "frames_processed": len(all_readings),
        "duration_seconds": frames[-1][0] if frames else 0,
    }


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract dialysis machine readings from video",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python pipeline.py /path/to/video.mp4
  python pipeline.py /path/to/video.mp4 --interval 5.0
  python pipeline.py /path/to/video.mp4 --output-dir results/
        """,
    )
    parser.add_argument("video", help="Path to video file")
    parser.add_argument("--output-dir", help="Output directory (default: video_name_extraction)")
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Frame extraction interval in seconds (default: 1.0)",
    )

    args = parser.parse_args()

    try:
        result = process_video(
            args.video, output_dir=args.output_dir, interval_seconds=args.interval
        )

        print(f"\n{'='*70}")
        print("✓ Pipeline completed successfully")
        print(f"  Processed {result['frames_processed']} frames")
        print(f"  Output: {result['output_json']}")
        print(f"{'='*70}\n")

    except Exception as e:
        print(f"\n✗ Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
