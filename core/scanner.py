"""
Scanner v2 - Recursive scanner with content indexing and metadata extraction
USM Solutions Advanced Searcher
"""

import os
import time
import logging
import threading
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Callable, List, Dict, Optional, Set

from core.database import DatabaseManager
from core.content_indexer import extract_text, get_file_metadata

logger = logging.getLogger(__name__)

FILE_TYPES: Dict[str, List[str]] = {
    "Image":      [".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tiff",
                   ".tif", ".ico", ".svg", ".heic", ".raw", ".cr2", ".nef",
                   ".orf", ".dng", ".psd", ".ai", ".avif"],
    "Video":      [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm",
                   ".m4v", ".3gp", ".mpeg", ".mpg", ".ts", ".vob"],
    "Audio":      [".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a",
                   ".opus", ".aiff", ".alac"],
    "Document":   [".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt",
                   ".txt", ".rtf", ".odt", ".ods", ".odp", ".csv", ".md",
                   ".rst", ".json", ".xml", ".yaml", ".yml", ".sql"],
    "Archive":    [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
                   ".cab", ".iso"],
    "Executable": [".exe", ".msi", ".bat", ".cmd", ".ps1", ".sh", ".dll"],
    "Code":       [".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css",
                   ".json", ".xml", ".java", ".cpp", ".c", ".h", ".cs",
                   ".php", ".rb", ".go", ".rs", ".swift", ".kt", ".dart",
                   ".lua", ".r", ".scala", ".asm", ".env", ".toml"],
    "Font":       [".ttf", ".otf", ".woff", ".woff2"],
    "Database":   [".db", ".sqlite", ".sqlite3", ".mdb", ".accdb"],
    "3D":         [".blend", ".fbx", ".obj", ".stl", ".max", ".skp", ".3ds"],
}

EXT_TO_TYPE: Dict[str, str] = {}
for _ftype, _exts in FILE_TYPES.items():
    for _ext in _exts:
        EXT_TO_TYPE[_ext] = _ftype

BATCH_SIZE       = 500
HASH_MAX_SIZE    = 50 * 1024 * 1024
CONTENT_MAX_SIZE = 20 * 1024 * 1024   # only index content for files ≤ 20 MB

# Extensions to extract content from
CONTENT_EXTS = {
    ".txt", ".md", ".rst", ".log", ".ini", ".cfg", ".conf",
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css",
    ".cpp", ".c", ".h", ".cs", ".java", ".kt", ".go", ".rs",
    ".dart", ".swift", ".php", ".rb", ".sh", ".bat", ".ps1",
    ".sql", ".r", ".scala", ".lua",
    ".json", ".xml", ".yaml", ".yml", ".toml", ".env", ".csv",
    ".pdf", ".docx", ".doc", ".xlsx", ".xls",
}


def classify_extension(ext: str) -> str:
    return EXT_TO_TYPE.get(ext.lower(), "Other")


def compute_md5(filepath: str) -> Optional[str]:
    try:
        size = os.path.getsize(filepath)
        h = hashlib.md5()
        with open(filepath, "rb") as f:
            if size > HASH_MAX_SIZE:
                h.update(f.read(8192))
            else:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
        return h.hexdigest()
    except (OSError, PermissionError):
        return None


SKIP_DIRS = {
    "$recycle.bin", "system volume information", "windows",
    "windowsapps", ".git", "__pycache__", "node_modules",
    ".vs", ".idea", "venv", ".venv",
}


class ScanWorker(threading.Thread):
    """Background scanner — fast by default, content indexing is opt-in."""

    def __init__(
        self,
        root_path: str,
        db: DatabaseManager,
        progress_cb: Callable[[int, str], None] = None,
        complete_cb: Callable[[int, float], None] = None,
        excluded_dirs: Set[str] = None,
        compute_hashes: bool = False,
        index_content: bool = False,    # OFF by default for speed
        extract_metadata: bool = False, # OFF by default for speed
    ):
        super().__init__(daemon=True, name="ScanWorker")
        self.root_path       = root_path
        self.db              = db
        self.progress_cb     = progress_cb or (lambda c, p: None)
        self.complete_cb     = complete_cb or (lambda c, d: None)
        self.excluded_dirs   = excluded_dirs or set()
        self.compute_hashes  = compute_hashes
        self.index_content   = index_content
        self.extract_metadata = extract_metadata

        self._pause_event = threading.Event()
        self._pause_event.set()
        self._stop_event  = threading.Event()

        self.scanned_count = 0
        self.start_time: float = 0.0

    def pause(self):
        self._pause_event.clear()

    def resume(self):
        self._pause_event.set()

    def stop(self):
        self._stop_event.set()
        self._pause_event.set()

    @property
    def is_paused(self) -> bool:
        return not self._pause_event.is_set()

    def run(self):
        self.start_time    = time.perf_counter()
        self.scanned_count = 0
        batch: List[Dict]  = []

        logger.info("Scan started: %s (content=%s)", self.root_path, self.index_content)
        try:
            for record in self._walk():
                if self._stop_event.is_set():
                    break
                self._pause_event.wait()

                batch.append(record)
                self.scanned_count += 1

                if len(batch) >= BATCH_SIZE:
                    self.db.bulk_upsert(batch)
                    batch.clear()
                    self.progress_cb(self.scanned_count, record["filepath"])

            if batch:
                self.db.bulk_upsert(batch)

            duration = time.perf_counter() - self.start_time
            self.db.add_scan_history(self.root_path, self.scanned_count, duration)
            logger.info("Scan complete: %d files in %.2fs", self.scanned_count, duration)
            self.complete_cb(self.scanned_count, duration)

        except Exception as exc:
            logger.exception("Scanner error: %s", exc)

    def _walk(self):
        now   = datetime.now().timestamp()
        stack = [self.root_path]

        while stack:
            current = stack.pop()
            try:
                entries = list(os.scandir(current))
            except PermissionError:
                continue

            for entry in entries:
                if self._stop_event.is_set():
                    return
                try:
                    if entry.is_dir(follow_symlinks=False):
                        if (entry.name.lower() in SKIP_DIRS or
                                entry.path in self.excluded_dirs):
                            continue
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        yield self._build_record(entry, now)
                except (OSError, PermissionError):
                    continue

    def _build_record(self, entry: os.DirEntry, now: float) -> Dict:
        try:
            stat     = entry.stat()
            size     = stat.st_size
            created  = stat.st_ctime
            modified = stat.st_mtime
        except OSError:
            size, created, modified = 0, now, now

        ext       = Path(entry.name).suffix.lower()
        file_type = classify_extension(ext)

        # MD5 (optional - slow for large files)
        md5 = compute_md5(entry.path) if self.compute_hashes else None

        # All metadata defaults to None (fast path)
        content_text = None
        word_count   = None
        line_count   = None
        page_count   = None
        width_px     = None
        height_px    = None
        duration_s   = None
        extra_meta   = None

        # Content extraction (opt-in)
        if self.index_content and ext in CONTENT_EXTS and size <= CONTENT_MAX_SIZE:
            try:
                content_text = extract_text(entry.path)
                if content_text:
                    line_count = content_text.count("\n")
                    word_count = len(content_text.split())
            except Exception:
                pass

        # Dimension/duration metadata (opt-in via extract_metadata)
        if self.extract_metadata and file_type in ("Image", "Video"):
            try:
                meta       = get_file_metadata(entry.path)
                word_count = meta.get("word_count") or word_count
                line_count = meta.get("line_count") or line_count
                page_count = meta.get("page_count")
                width_px   = meta.get("width_px")
                height_px  = meta.get("height_px")
                duration_s = meta.get("duration_s")
                extra_meta = meta.get("extra")
            except Exception:
                pass

        return {
            "filename":     entry.name,
            "filepath":     entry.path,
            "extension":    ext,
            "file_type":    file_type,
            "size_bytes":   size,
            "created_at":   created,
            "modified_at":  modified,
            "hash_md5":     md5,
            "indexed_at":   now,
            "content_text": content_text,
            "word_count":   word_count,
            "line_count":   line_count,
            "page_count":   page_count,
            "width_px":     width_px,
            "height_px":    height_px,
            "duration_s":   duration_s,
            "extra_meta":   extra_meta,
        }
