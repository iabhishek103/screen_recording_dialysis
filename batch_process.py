#!/usr/bin/env python3
"""
Batch process multiple dialysis machine videos.

Usage:
    python batch_process.py <videos_dir> [--output-dir OUTPUT] [--interval 1.0]
"""

import json
import sys
from pathlib import Path

from pipeline import process_video


def batch_process(videos_dir: Path, output_base: Path, interval_seconds: float = 1.0):
    """
    Process all video files in a directory.
    """
    videos_dir = Path(videos_dir)
    output_base = Path(output_base)

    if not videos_dir.exists():
        raise FileNotFoundError(f"Videos directory not found: {videos_dir}")

    output_base.mkdir(exist_ok=True, parents=True)

    # Find all video files
    video_extensions = {".mp4", ".MP4", ".mov", ".MOV", ".avi", ".AVI"}
    videos = [f for f in videos_dir.iterdir() if f.suffix in video_extensions]

    if not videos:
        print(f"No video files found in {videos_dir}")
        return

    print(f"Found {len(videos)} video files")
    print()

    results = []
    errors = []

    for i, video_path in enumerate(sorted(videos), 1):
        print(f"[{i}/{len(videos)}] Processing {video_path.name}...")

        try:
            result = process_video(
                video_path,
                output_dir=output_base / video_path.stem,
                interval_seconds=interval_seconds,
            )
            results.append(result)
        except Exception as e:
            print(f"  ERROR: {e}")
            errors.append({"video": str(video_path), "error": str(e)})

        print()

    # Write summary
    summary_path = output_base / "batch_summary.json"
    summary = {
        "total_videos": len(videos),
        "successfully_processed": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    }

    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*70}")
    print(f"Batch processing complete")
    print(f"  Processed: {len(results)}/{len(videos)}")
    print(f"  Summary: {summary_path}")
    print(f"{'='*70}\n")

    return summary


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Batch process dialysis machine videos")
    parser.add_argument("videos_dir", help="Directory containing video files")
    parser.add_argument(
        "--output-dir", default="batch_extraction", help="Output directory for results"
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Frame extraction interval in seconds (default: 1.0)",
    )

    args = parser.parse_args()

    try:
        batch_process(args.videos_dir, Path(args.output_dir), interval_seconds=args.interval)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
