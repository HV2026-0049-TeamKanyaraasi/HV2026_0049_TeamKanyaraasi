from __future__ import annotations
import os

# Try to import Pillow (PIL). If unavailable, classifier will gracefully return unknown.
PIL_AVAILABLE = True
try:
    from PIL import Image, ImageStat
except Exception:
    PIL_AVAILABLE = False

# Simple heuristic image classifier for leak types.
# This is intentionally small and CPU-friendly. It computes
# brightness, edge/contrast heuristics to guess leak vs wet wall.
# If Pillow is unavailable or image unreadable, return unknown/unavailable.

CLASS_LABELS = [
    "pipe_leak",
    "tap_drip",
    "tank_overflow",
    "wet_wall",
    "valve_issue",
    "unknown",
]


def classify_image(path: str) -> dict:
    """Analyze the image at path and return classification dict:
    {"classification": str, "confidence": float or None}

    If Pillow is not installed or image cannot be read, returns {"classification":"unknown","confidence":None}.
    """
    if not PIL_AVAILABLE:
        return {"classification": "unknown", "confidence": None}

    try:
        if not os.path.exists(path):
            return {"classification": "unknown", "confidence": None}
        img = Image.open(path).convert("L")
        # downsize to speed up
        img = img.resize((200, 200))
        stat = ImageStat.Stat(img)
        mean = stat.mean[0]
        stddev = stat.stddev[0] if stat.stddev else 0.0

        # bright areas may indicate water reflection; high contrast may indicate dripping
        bright_ratio = sum(1 for p in img.getdata() if p > 200) / float(img.size[0] * img.size[1])

        # heuristic scoring
        score = (mean / 255.0) * 0.4 + (min(stddev / 128.0, 1.0)) * 0.3 + bright_ratio * 0.3
        confidence = round(min(1.0, max(0.0, score)), 4)

        # classify by heuristics
        if bright_ratio > 0.02 and mean > 100 and stddev > 20:
            cls = "pipe_leak"
        elif bright_ratio > 0.01 and mean > 90:
            cls = "tank_overflow"
        elif stddev < 10 and mean < 80:
            cls = "wet_wall"
        elif stddev > 40 and bright_ratio < 0.01:
            cls = "tap_drip"
        else:
            cls = "unknown"

        return {"classification": cls, "confidence": confidence}
    except Exception:
        return {"classification": "unknown", "confidence": None}
