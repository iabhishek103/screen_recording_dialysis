# Dialysis Machine Video Reading Extraction Pipeline

This pipeline automatically extracts key readings from screen recordings of Fresenius 4008 S dialysis machines and outputs them in a structured JSON format.

## Overview

The pipeline performs the following steps:

1. **Frame Extraction** — Extracts frames from video at regular intervals (default: 1 second)
2. **Region Cropping** — Crops predefined reading value boxes from each frame
3. **OCR Processing** — Uses Paddle OCR to extract text from the reading boxes
4. **Text Parsing** — Validates and normalizes extracted values (numbers, time durations)
5. **JSON Output** — Saves structured readings with confidence scores

## Features

- ✓ Automated end-to-end processing
- ✓ Batch processing of multiple videosp
- ✓ Confidence scores for each reading
- ✓ Validates numeric and time formats
- ✓ Detailed logging and error handling
- ✓ Supports custom frame extraction intervals

## Setup

### Prerequisites

- Python 3.10
- `python3.10` should be available on your PATH

### Installation

1. Clone/navigate to the project directory
2. Create and activate a Python 3.10 virtual environment:

```bash
python3.10 -m venv .venv
source .venv/bin/activate
```

3. Install Python dependencies:

```bash
pip install -r requirements.txt
```

If `python3.10` is not installed, install it through your OS package manager or a Python version manager such as `pyenv`. If your system does not already provide Python 3.10, you must install it before running this project.

## Usage

### Single Video Processing

```bash
python pipeline.py <video_file>
```

**Examples:**

```bash
# Basic usage
python pipeline.py /Users/abhishek/Downloads/GH010021.MP4

# Extract every 5 seconds instead of every second
python pipeline.py /Users/abhishek/Downloads/GH010021.MP4 --interval 5.0

# Specify custom output directory
python pipeline.py /Users/abhishek/Downloads/GH010021.MP4 --output-dir results/my_extraction
```

### Batch Processing Multiple Videos

```bash
python batch_process.py <videos_directory>
```

**Examples:**

```bash
# Process all videos in Downloads
python batch_process.py /Users/abhishek/Downloads

# Process with custom output and interval
python batch_process.py /Users/abhishek/Downloads --output-dir batch_results --interval 5.0
```

## Output Format

### Single Video Output

For each video, a JSON file is created at `{output_dir}/readings.json`:

```json
{
  "source_video": "/path/to/video.mp4",
  "extraction_timestamp": "2026-05-08T14:30:22.123456",
  "machine": {
    "vendor_family": "Fresenius",
    "model": "4008 S"
  },
  "frames": [
    {
      "timestamp_seconds": 0.0,
      "frame_number": 0,
      "session_state": null,
      "readings": {
        "uf_volume_ml": {
          "value": "0",
          "unit": "ml",
          "confidence": 0.95
        },
        "uf_time_left": {
          "value": "0:00",
          "unit": "h:min",
          "confidence": 0.92
        },
        "uf_rate_ml_h": {
          "value": "0",
          "unit": "ml/h",
          "confidence": 0.94
        },
        "uf_goal_ml": {
          "value": "2000",
          "unit": "ml",
          "confidence": 0.96
        },
        "effective_blood_flow_ml_min": {
          "value": "263",
          "unit": "ml/min",
          "confidence": 0.98
        },
        "cumulative_blood_volume_l": {
          "value": "0.0",
          "unit": "l",
          "confidence": 0.97
        }
      },
      "notes": []
    },
    ...
  ],
  "summary": {
    "total_frames": 120,
    "extraction_interval_seconds": 1.0,
    "duration_seconds": 119.5
  }
}
```

### Batch Processing Output

A summary file is created at `{output_dir}/batch_summary.json`:

```json
{
  "total_videos": 5,
  "successfully_processed": 5,
  "failed": 0,
  "results": [
    {
      "video": "/path/to/video1.mp4",
      "output_dir": "batch_extraction/video1",
      "output_json": "batch_extraction/video1/readings.json",
      "frames_processed": 120,
      "duration_seconds": 119.5
    },
    ...
  ],
  "errors": []
}
```

## Reading Fields

The pipeline extracts the following readings from the Fresenius 4008 S screen:

| Field | Unit | Type | Description |
|-------|------|------|-------------|
| `uf_volume_ml` | ml | number | Ultrafiltration volume |
| `uf_time_left` | h:min | time | Time remaining in session |
| `uf_rate_ml_h` | ml/h | number | Ultrafiltration rate |
| `uf_goal_ml` | ml | number | Ultrafiltration goal |
| `effective_blood_flow_ml_min` | ml/min | number | Effective blood flow rate |
| `cumulative_blood_volume_l` | l | number | Total blood volume processed |

## Confidence Scores

Each reading includes a confidence score (0.0 to 1.0) indicating OCR quality:
- **1.0** — Very high confidence (clear, readable text)
- **0.9-0.99** — High confidence
- **0.7-0.89** — Medium confidence
- **< 0.7** — Low confidence (may need manual verification)

## Configuration

### Adjusting Cropping Coordinates

If readings are not being extracted correctly, you may need to adjust the `READING_BOXES` coordinates in `pipeline.py`. These coordinates define where on the screen each reading value appears.

To find new coordinates:
1. Extract a frame from your video
2. View it and measure pixel positions of the reading boxes
3. Update the coordinates in the `READING_BOXES` dictionary

### OCR Strategy

The pipeline uses open-source Tesseract OCR via `pytesseract`.

The existing `vision_ocr.swift` helper is no longer required for OCR processing.
If you want to change OCR behavior, update the `run_ocr_on_image()` function in `pipeline.py`.

## Troubleshooting

### "Failed to open video"
- Ensure the video file exists and is readable
- Check that OpenCV can handle this video format (try converting to MP4)

### "OCR error" or low confidence scores
- The reading boxes may be misaligned for your specific video
- Try adjusting the coordinates in `READING_BOXES`
- Check that the screen region is clearly visible in the video

### Slow processing
- Use a larger `--interval` value (e.g., `--interval 5.0` extracts every 5 seconds)
- Process videos in parallel (run multiple scripts in different terminals)

## Performance

Typical processing times on modern hardware:
- **Frame extraction**: 10-50ms per frame
- **OCR processing**: 100-500ms per frame
- **Overall**: 2-10 minutes for a typical 10-minute video at 1-second intervals

To speed up:
- Increase extraction interval to 5 seconds: `-interval 5.0`
- Process only key timestamps instead of all frames

## Next Steps

Future enhancements could include:

1. **Session State Detection** — Automatically detect preparation/running/stopping states
2. **Trend Analysis** — Track reading changes over time
3. **Anomaly Detection** — Flag unusual reading patterns
4. **Multi-Model Support** — Handle different dialysis machine models
5. **UI Inspection** — Detect and handle different screen layouts
6. **Batch Optimization** — Process videos in parallel

## License

Internal use only.

## Support

For issues or questions, check the troubleshooting section or examine the detailed logs in the output directory.
