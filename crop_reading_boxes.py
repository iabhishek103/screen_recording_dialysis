from pathlib import Path
from PIL import Image

SOURCE = Path("frames/GH010021.MP4.png")
OUT_DIR = Path("reading_boxes")

# Coordinates are for the 675x1200 sample thumbnail. They target the
# stable black value boxes on the right side of the Fresenius 4008 S screen.
BOXES = {
    "uf_volume_ml": (515, 320, 582, 356),
    "uf_time_left": (515, 365, 582, 402),
    "uf_rate_ml_h": (515, 410, 582, 447),
    "uf_goal_ml": (515, 455, 582, 493),
    "effective_blood_flow_ml_min": (515, 500, 582, 538),
    "cumulative_blood_volume_l": (515, 545, 582, 582),
}

OUT_DIR.mkdir(exist_ok=True)
image = Image.open(SOURCE)

for name, box in BOXES.items():
    crop = image.crop(box)
    # Upscale to give OCR more pixels to work with.
    crop = crop.resize((crop.width * 4, crop.height * 4), Image.Resampling.LANCZOS)
    path = OUT_DIR / f"{name}.png"
    crop.save(path)
    print(path)
