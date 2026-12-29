from pathlib import Path
from PIL import Image
import re
import csv
import random

# Configuration
ROOT_FOLDER = Path(".")
OUTPUT_FOLDER = ROOT_FOLDER / "anon"
CROP_TOP = 450

# Filename pattern
pattern = re.compile(r"^([A-Za-z0-9.-]+)-2026-PADUA-Shortlist\.png$")

# Create output folder
OUTPUT_FOLDER.mkdir(exist_ok=True)

# Find matching PNG files recursively, excluding the output folder
files = [
    file for file in ROOT_FOLDER.rglob("*.png")
    if OUTPUT_FOLDER not in file.parents
    and pattern.fullmatch(file.name)
]

# Randomize order so IDs do not reveal alphabetical username order
random.shuffle(files)

# Store username-to-ID mapping
mapping = []

for i, file in enumerate(files, start=1):

    username = pattern.fullmatch(file.name).group(1)
    anon_id = f"{i:02d}"

    new_filename = f"{anon_id}-2026-PADUA-Shortlist.png"
    output_path = OUTPUT_FOLDER / new_filename

    # Open, crop, and save the anonymized copy
    with Image.open(file) as img:
        width, height = img.size

        if height <= CROP_TOP:
            print(f"Skipping {file.name}: image is too short")
            continue

        cropped = img.crop((0, CROP_TOP, width, height))
        cropped.save(output_path)

    mapping.append({
        "username": username,
        "ID": anon_id
    })

    print(f"{file.name} -> {new_filename}")

# Write CSV mapping
csv_path = OUTPUT_FOLDER / "mapping.csv"

with csv_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["username", "ID"])
    writer.writeheader()
    writer.writerows(mapping)

print(f"\nProcessed {len(mapping)} images.")
print(f"Output folder: {OUTPUT_FOLDER}")
print(f"Mapping CSV: {csv_path}")