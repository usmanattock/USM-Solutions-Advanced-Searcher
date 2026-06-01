"""
File System Watcher - Real-time monitoring with watchdog
USM Solutions Advanced Searcher
"""

import os
import logging
import time
from pathlib import Path
from datetime import datetime
from typing import Callable

from core.database import DatabaseManager
from core.scanner import classify_extension, compute_md5, CONTENT_EXTS, CONTENT_MAX_SIZE
from core.content_indexer import extract_text, get_file_metadata

logger = logging.getLogger(__name__)

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileDeletedEvent, FileMovedEvent, FileModifiedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    logger.warning("watchdog not installed – real-time monitoring disabled")


class USMEventHandler(FileSystemEventHandler if WATCHDOG_AVAILABLE else object):
    """Handles file system events and updates the database."""

    def __init__(self, db: DatabaseManager, update_cb: Callable = None,
                 index_content: bool = False, extract_metadata: bool = False):
        if WATCHDOG_AVAILABLE:
            super().__init__()
        self.db = db
        self.update_cb = update_cb or (lambda action, path: None)
        self.index_content = index_content
        self.extract_metadata = extract_metadata

    def on_created(self, event):
        if event.is_directory:
            return
        self._index_file(event.src_path)
        self.update_cb("created", event.src_path)
        logger.debug("Watcher: file created %s", event.src_path)

    def on_deleted(self, event):
        if event.is_directory:
            return
        self.db.delete_file(event.src_path)
        self.update_cb("deleted", event.src_path)
        logger.debug("Watcher: file deleted %s", event.src_path)

    def on_moved(self, event):
        if event.is_directory:
            return
        self.db.delete_file(event.src_path)
        self._index_file(event.dest_path)
        self.update_cb("moved", event.dest_path)

    def on_modified(self, event):
        if event.is_directory:
            return
        self._index_file(event.src_path)
        self.update_cb("modified", event.src_path)

    def _index_file(self, filepath: str):
        try:
            stat = os.stat(filepath)
            name = os.path.basename(filepath)
            ext = Path(name).suffix.lower()
            now = datetime.now().timestamp()
            
            content_text = None
            word_count   = None
            line_count   = None
            page_count   = None
            width_px     = None
            height_px    = None
            duration_s   = None
            extra_meta   = None

            # Optional content extraction
            if self.index_content and ext in CONTENT_EXTS and stat.st_size <= CONTENT_MAX_SIZE:
                try:
                    content_text = extract_text(filepath)
                    if content_text:
                        line_count = content_text.count("\n")
                        word_count = len(content_text.split())
                except Exception:
                    pass

            # Optional metadata extraction
            file_type = classify_extension(ext)
            if self.extract_metadata and file_type in ("Image", "Video"):
                try:
                    meta = get_file_metadata(filepath)
                    word_count = meta.get("word_count") or word_count
                    line_count = meta.get("line_count") or line_count
                    page_count = meta.get("page_count")
                    width_px   = meta.get("width_px")
                    height_px  = meta.get("height_px")
                    duration_s = meta.get("duration_s")
                    extra_meta = meta.get("extra")
                except Exception:
                    pass

            self.db.upsert_file({
                "filename":   name,
                "filepath":   filepath,
                "extension":  ext,
                "file_type":  file_type,
                "size_bytes": stat.st_size,
                "created_at": stat.st_ctime,
                "modified_at": stat.st_mtime,
                "hash_md5":   None,
                "indexed_at": now,
                "content_text": content_text,
                "word_count":   word_count,
                "line_count":   line_count,
                "page_count":   page_count,
                "width_px":     width_px,
                "height_px":    height_px,
                "duration_s":   duration_s,
                "extra_meta":   extra_meta,
            })
        except (OSError, PermissionError) as e:
            logger.warning("Watcher index error %s: %s", filepath, e)


class FileWatcher:
    """Manages watchdog observers for multiple paths."""

    def __init__(self, db: DatabaseManager, update_cb: Callable = None):
        self.db = db
        self.update_cb = update_cb
        self._observer: Optional["Observer"] = None
        self._watched_paths = []

    def watch(self, paths: list, index_content: bool = False, extract_metadata: bool = False):
        if not WATCHDOG_AVAILABLE:
            logger.warning("watchdog unavailable – skipping watcher")
            return
        self.stop()
        self._observer = Observer()
        handler = USMEventHandler(self.db, self.update_cb, index_content, extract_metadata)
        for path in paths:
            if os.path.isdir(path):
                self._observer.schedule(handler, path, recursive=True)
                self._watched_paths.append(path)
                logger.info("Watching: %s", path)
        self._observer.start()

    def stop(self):
        if self._observer and self._observer.is_alive():
            self._observer.stop()
            self._observer.join(timeout=3)
            logger.info("Watcher stopped")
        self._observer = None
        self._watched_paths.clear()

    @property
    def is_running(self) -> bool:
        return self._observer is not None and self._observer.is_alive()
