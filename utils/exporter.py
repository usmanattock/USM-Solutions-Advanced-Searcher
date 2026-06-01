"""
Exporter - Export search results to CSV, TXT, JSON
USM Solutions Advanced Searcher
"""

import csv
import json
import logging
import os
from datetime import datetime
from typing import List

logger = logging.getLogger(__name__)


def _format_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


def _ts_to_str(ts) -> str:
    if not ts:
        return ""
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return str(ts)


def _row_to_dict(row) -> dict:
    return {
        "filename":     row["filename"],
        "file_type":    row["file_type"],
        "extension":    row["extension"],
        "size":         _format_size(row["size_bytes"] or 0),
        "size_bytes":   row["size_bytes"],
        "filepath":     row["filepath"],
        "modified_at":  _ts_to_str(row["modified_at"]),
        "created_at":   _ts_to_str(row["created_at"]),
    }


def export_csv(rows: List, output_path: str) -> bool:
    try:
        fields = ["filename", "file_type", "extension", "size", "filepath", "modified_at", "created_at"]
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(_row_to_dict(row))
        logger.info("Exported CSV: %s (%d rows)", output_path, len(rows))
        return True
    except Exception as e:
        logger.error("CSV export failed: %s", e)
        return False


def export_json(rows: List, output_path: str) -> bool:
    try:
        data = [_row_to_dict(row) for row in rows]
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Exported JSON: %s (%d rows)", output_path, len(rows))
        return True
    except Exception as e:
        logger.error("JSON export failed: %s", e)
        return False


def export_txt(rows: List, output_path: str) -> bool:
    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(f"USM Solutions Advanced Searcher – Export\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total files: {len(rows)}\n")
            f.write("=" * 80 + "\n\n")
            for row in rows:
                d = _row_to_dict(row)
                f.write(f"Name     : {d['filename']}\n")
                f.write(f"Type     : {d['file_type']} ({d['extension']})\n")
                f.write(f"Size     : {d['size']}\n")
                f.write(f"Path     : {d['filepath']}\n")
                f.write(f"Modified : {d['modified_at']}\n")
                f.write("-" * 60 + "\n")
        logger.info("Exported TXT: %s", output_path)
        return True
    except Exception as e:
        logger.error("TXT export failed: %s", e)
        return False
