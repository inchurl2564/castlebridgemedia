#!/usr/bin/env python3
"""Make small copies of book covers and author photos for lists (needs Pillow: pip install pillow).

Covers -> images/covers/thumbs/ (360 px wide), author photos -> images/authors/thumbs/ (240 px).
build.py uses a thumbnail when one exists and falls back to the full image otherwise.
Re-run after adding covers or photos:  python3 tools/make-thumbnails.py
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder, size in (("images/covers", (360, 540)), ("images/authors", (240, 240))):
    src = os.path.join(ROOT, folder)
    out = os.path.join(src, "thumbs")
    os.makedirs(out, exist_ok=True)
    for name in sorted(os.listdir(src)):
        if not name.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        im = Image.open(os.path.join(src, name)).convert("RGB")
        im.thumbnail(size, Image.LANCZOS)
        im.save(os.path.join(out, name), quality=82, optimize=True, progressive=True)
    print(folder, "->", len(os.listdir(out)), "thumbnails")
