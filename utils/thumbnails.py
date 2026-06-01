"""
Thumbnail Generator - Image and video previews with caching
USM Solutions Advanced Searcher
"""

import os
import logging
import hashlib
import threading
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
THUMB_DIR = BASE_DIR / "thumbnails"
THUMB_DIR.mkdir(parents=True, exist_ok=True)

THUMB_SIZE = (220, 160)

try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logger.warning("Pillow not installed – image thumbnails disabled")

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    logger.warning("OpenCV not installed – video thumbnails disabled")

_cache_lock = threading.Lock()
_memory_cache: dict = {}
MAX_MEMORY_CACHE = 300


def _thumb_path(filepath: str) -> Path:
    """Return the thumbnail cache path for a given file."""
    h = hashlib.md5(filepath.encode()).hexdigest()
    return THUMB_DIR / f"{h}.png"


def get_image_thumbnail(filepath: str, size: Tuple[int, int] = THUMB_SIZE) -> Optional[Image.Image]:
    """Return a PIL Image thumbnail (thread-safe, cached)."""
    if not PIL_AVAILABLE:
        return None

    with _cache_lock:
        if filepath in _memory_cache:
            return _memory_cache[filepath]

    tp = _thumb_path(filepath)
    try:
        if tp.exists():
            img = Image.open(tp)
        else:
            img = Image.open(filepath)
            img.thumbnail(size, Image.LANCZOS)
            img.save(tp, "PNG")

        with _cache_lock:
            if len(_memory_cache) >= MAX_MEMORY_CACHE:
                # Evict oldest entry
                oldest = next(iter(_memory_cache))
                del _memory_cache[oldest]
            _memory_cache[filepath] = img

        return img
    except Exception as e:
        logger.debug("Thumbnail error for %s: %s", filepath, e)
        return None


def get_video_thumbnail(filepath: str, size: Tuple[int, int] = THUMB_SIZE) -> Optional[Image.Image]:
    """Extract a frame from video and return thumbnail."""
    if not CV2_AVAILABLE or not PIL_AVAILABLE:
        return None

    with _cache_lock:
        if filepath in _memory_cache:
            return _memory_cache[filepath]

    tp = _thumb_path(filepath)
    try:
        if not tp.exists():
            cap = cv2.VideoCapture(filepath)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            cap.set(cv2.CAP_PROP_POS_FRAMES, min(30, frame_count // 2))
            ret, frame = cap.read()
            cap.release()
            if not ret:
                return None
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame)
            img.thumbnail(size, Image.LANCZOS)
            img.save(tp, "PNG")
        else:
            img = Image.open(tp)

        with _cache_lock:
            if len(_memory_cache) >= MAX_MEMORY_CACHE:
                oldest = next(iter(_memory_cache))
                del _memory_cache[oldest]
            _memory_cache[filepath] = img
        return img
    except Exception as e:
        logger.debug("Video thumbnail error %s: %s", filepath, e)
        return None


def clear_cache():
    """Clear in-memory and on-disk thumbnail cache."""
    with _cache_lock:
        _memory_cache.clear()
    for f in THUMB_DIR.glob("*.png"):
        try:
            f.unlink()
        except OSError:
            pass
    logger.info("Thumbnail cache cleared")
