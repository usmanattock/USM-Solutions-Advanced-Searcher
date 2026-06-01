"""
Content Indexer - Extract searchable text from files
USM Solutions Advanced Searcher

Supports: PDF, DOCX, XLSX, PPTX, TXT, MD, CSV, JSON, XML, YAML,
          Python, JS, HTML, CSS, and all code files.
"""

import os
import re
import csv
import json
import logging
import threading
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ── Optional heavy parsers (graceful fallback if not installed) ───────────────

try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    try:
        import pypdf as PyPDF2
        PYPDF2_AVAILABLE = True
    except ImportError:
        PYPDF2_AVAILABLE = False

try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

# Max chars to extract per file (keeps DB lean)
MAX_CHARS = 8000
MAX_FILE_SIZE = 20 * 1024 * 1024   # skip files > 20 MB


# ── Text extraction dispatch ──────────────────────────────────────────────────

TEXT_EXTENSIONS = {
    # Plain text
    ".txt", ".md", ".rst", ".log", ".ini", ".cfg", ".conf",
    # Code
    ".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".css",
    ".cpp", ".c", ".h", ".cs", ".java", ".kt", ".go", ".rs",
    ".dart", ".swift", ".php", ".rb", ".sh", ".bat", ".ps1",
    ".sql", ".r", ".scala", ".lua", ".asm",
    # Data
    ".json", ".xml", ".yaml", ".yml", ".toml", ".env", ".csv",
    # Config
    ".gitignore", ".dockerfile",
}


def extract_text(filepath: str) -> Optional[str]:
    """
    Extract plain text from a file for FTS indexing.
    Returns None on failure or unsupported type.
    """
    try:
        size = os.path.getsize(filepath)
        if size == 0 or size > MAX_FILE_SIZE:
            return None
    except OSError:
        return None

    ext = Path(filepath).suffix.lower()

    try:
        if ext == ".pdf":
            return _extract_pdf(filepath)
        elif ext in (".docx", ".doc"):
            return _extract_docx(filepath)
        elif ext in (".xlsx", ".xls"):
            return _extract_xlsx(filepath)
        elif ext == ".csv":
            return _extract_csv(filepath)
        elif ext in (".json",):
            return _extract_json(filepath)
        elif ext in (".xml", ".html", ".htm", ".svg"):
            return _extract_xml(filepath)
        elif ext in TEXT_EXTENSIONS:
            return _extract_plain(filepath)
        else:
            return None
    except Exception as e:
        logger.debug("Content extract failed %s: %s", filepath, e)
        return None


def _extract_plain(filepath: str) -> Optional[str]:
    """Read plain text / code files."""
    for enc in ("utf-8", "utf-16", "latin-1", "cp1252"):
        try:
            with open(filepath, "r", encoding=enc, errors="ignore") as f:
                text = f.read(MAX_CHARS)
            # Collapse whitespace
            return re.sub(r"\s+", " ", text).strip()
        except Exception:
            continue
    return None


def _extract_pdf(filepath: str) -> Optional[str]:
    if not PYPDF2_AVAILABLE:
        return None
    parts = []
    try:
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages[:15]:   # first 15 pages
                try:
                    parts.append(page.extract_text() or "")
                except Exception:
                    continue
        text = " ".join(parts)
        return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]
    except Exception as e:
        logger.debug("PDF extract error %s: %s", filepath, e)
        return None


def _extract_docx(filepath: str) -> Optional[str]:
    if not DOCX_AVAILABLE:
        return None
    try:
        doc = DocxDocument(filepath)
        text = " ".join(p.text for p in doc.paragraphs if p.text.strip())
        return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]
    except Exception as e:
        logger.debug("DOCX extract error %s: %s", filepath, e)
        return None


def _extract_xlsx(filepath: str) -> Optional[str]:
    if not OPENPYXL_AVAILABLE:
        return None
    try:
        wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
        parts = []
        for ws in wb.worksheets[:3]:   # first 3 sheets
            for row in ws.iter_rows(max_row=200, values_only=True):
                row_text = " ".join(str(c) for c in row if c is not None)
                if row_text.strip():
                    parts.append(row_text)
        wb.close()
        text = " ".join(parts)
        return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]
    except Exception as e:
        logger.debug("XLSX extract error %s: %s", filepath, e)
        return None


def _extract_csv(filepath: str) -> Optional[str]:
    try:
        parts = []
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            for i, row in enumerate(reader):
                if i > 300:
                    break
                parts.append(" ".join(row))
        return " ".join(parts)[:MAX_CHARS]
    except Exception:
        return None


def _extract_json(filepath: str) -> Optional[str]:
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        # Flatten to string
        text = json.dumps(data, ensure_ascii=False)
        return re.sub(r'[{}\[\]",:]+', " ", text)[:MAX_CHARS]
    except Exception:
        return _extract_plain(filepath)


def _extract_xml(filepath: str) -> Optional[str]:
    """Strip XML/HTML tags and return plain text."""
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read(MAX_CHARS * 2)
        text = re.sub(r"<[^>]+>", " ", raw)
        text = re.sub(r"\s+", " ", text).strip()
        return text[:MAX_CHARS]
    except Exception:
        return None


# ── Metadata extraction ───────────────────────────────────────────────────────

def get_file_metadata(filepath: str) -> dict:
    """
    Return extra metadata dict for a file:
    word_count, line_count, page_count, dimensions, duration_s etc.
    All fields optional / None if not applicable.
    """
    meta = {
        "word_count": None,
        "line_count": None,
        "page_count": None,
        "width_px":   None,
        "height_px":  None,
        "duration_s": None,
        "extra":      None,   # JSON string for misc
    }
    ext = Path(filepath).suffix.lower()

    try:
        # ── Text / code ──
        if ext in TEXT_EXTENSIONS:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read(200_000)
            words = len(text.split())
            lines = text.count("\n")
            meta["word_count"] = words
            meta["line_count"] = lines

        # ── PDF ──
        elif ext == ".pdf" and PYPDF2_AVAILABLE:
            with open(filepath, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                meta["page_count"] = len(reader.pages)

        # ── DOCX ──
        elif ext in (".docx", ".doc") and DOCX_AVAILABLE:
            doc = DocxDocument(filepath)
            text = " ".join(p.text for p in doc.paragraphs)
            meta["word_count"] = len(text.split())
            meta["page_count"] = None   # not easily available

        # ── Image dimensions ──
        elif ext in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif",
                     ".tiff", ".tif", ".ico", ".heic", ".avif"}:
            try:
                from PIL import Image
                with Image.open(filepath) as img:
                    meta["width_px"], meta["height_px"] = img.size
                    meta["extra"] = json.dumps({
                        "mode": img.mode,
                        "format": img.format,
                    })
            except Exception:
                pass

        # ── Video ──
        elif ext in {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
                     ".webm", ".mpeg", ".m4v", ".3gp", ".ts"}:
            try:
                import cv2
                cap = cv2.VideoCapture(filepath)
                fps   = cap.get(cv2.CAP_PROP_FPS) or 1
                frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                cap.release()
                meta["duration_s"]  = round(frames / fps, 1) if fps > 0 else None
                meta["width_px"]    = w or None
                meta["height_px"]   = h or None
            except Exception:
                pass

    except Exception as e:
        logger.debug("Metadata extract error %s: %s", filepath, e)

    return meta
