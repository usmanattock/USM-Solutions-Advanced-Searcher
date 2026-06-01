"""
Database Manager v2 - FTS5 full-text search + ranked results + metadata
USM Solutions Advanced Searcher
"""

import sqlite3
import os
import json
import logging
import threading
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH  = BASE_DIR / "database" / "usm_index.db"


class DatabaseManager:
    """Thread-safe SQLite manager with FTS5 full-text search and ranked results."""

    _local = threading.local()

    def __init__(self, db_path: str = None):
        self.db_path = str(db_path or DB_PATH)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    # ── Connection ──────────────────────────────────────────────────────────

    def _get_connection(self) -> sqlite3.Connection:
        conn = getattr(self._local, "connection", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=20000")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA mmap_size=536870912")   # 512 MB
            conn.execute("PRAGMA page_size=4096")
            self._local.connection = conn
        return conn

    # ── Schema ──────────────────────────────────────────────────────────────

    def _init_db(self):
        conn = self._get_connection()
        with conn:
            conn.executescript("""
                -- Main file index
                CREATE TABLE IF NOT EXISTS files (
                    id           INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename     TEXT    NOT NULL,
                    filepath     TEXT    NOT NULL UNIQUE,
                    extension    TEXT,
                    file_type    TEXT,
                    size_bytes   INTEGER DEFAULT 0,
                    created_at   REAL,
                    modified_at  REAL,
                    hash_md5     TEXT,
                    indexed_at   REAL,
                    -- Content metadata
                    content_text TEXT,
                    word_count   INTEGER,
                    line_count   INTEGER,
                    page_count   INTEGER,
                    width_px     INTEGER,
                    height_px    INTEGER,
                    duration_s   REAL,
                    extra_meta   TEXT,
                    -- User data
                    tags         TEXT,
                    rank_score   REAL DEFAULT 0
                );

                -- Performance indexes
                CREATE INDEX IF NOT EXISTS idx_filename   ON files(filename COLLATE NOCASE);
                CREATE INDEX IF NOT EXISTS idx_extension  ON files(extension COLLATE NOCASE);
                CREATE INDEX IF NOT EXISTS idx_filepath   ON files(filepath);
                CREATE INDEX IF NOT EXISTS idx_file_type  ON files(file_type);
                CREATE INDEX IF NOT EXISTS idx_modified   ON files(modified_at);
                CREATE INDEX IF NOT EXISTS idx_size       ON files(size_bytes);
                CREATE INDEX IF NOT EXISTS idx_rank       ON files(rank_score DESC);

                -- FTS5 virtual table for full-text search inside files
                CREATE VIRTUAL TABLE IF NOT EXISTS files_fts USING fts5(
                    filename,
                    content_text,
                    filepath,
                    tags,
                    content='files',
                    content_rowid='id',
                    tokenize='unicode61 remove_diacritics 1'
                );

                -- Triggers to keep FTS in sync
                CREATE TRIGGER IF NOT EXISTS files_ai AFTER INSERT ON files BEGIN
                    INSERT INTO files_fts(rowid, filename, content_text, filepath, tags)
                    VALUES (new.id, new.filename, new.content_text, new.filepath, new.tags);
                END;

                CREATE TRIGGER IF NOT EXISTS files_ad AFTER DELETE ON files BEGIN
                    INSERT INTO files_fts(files_fts, rowid, filename, content_text, filepath, tags)
                    VALUES ('delete', old.id, old.filename, old.content_text, old.filepath, old.tags);
                END;

                CREATE TRIGGER IF NOT EXISTS files_au AFTER UPDATE ON files BEGIN
                    INSERT INTO files_fts(files_fts, rowid, filename, content_text, filepath, tags)
                    VALUES ('delete', old.id, old.filename, old.content_text, old.filepath, old.tags);
                    INSERT INTO files_fts(rowid, filename, content_text, filepath, tags)
                    VALUES (new.id, new.filename, new.content_text, new.filepath, new.tags);
                END;

                -- Saved searches
                CREATE TABLE IF NOT EXISTS saved_searches (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    name       TEXT NOT NULL,
                    query      TEXT NOT NULL,
                    filters    TEXT,
                    created_at REAL
                );

                -- Tags
                CREATE TABLE IF NOT EXISTS tags (
                    id       INTEGER PRIMARY KEY AUTOINCREMENT,
                    filepath TEXT NOT NULL,
                    tag      TEXT NOT NULL,
                    UNIQUE(filepath, tag)
                );
                CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(tag);

                -- Scan history
                CREATE TABLE IF NOT EXISTS scan_history (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    path       TEXT NOT NULL,
                    scanned_at REAL,
                    file_count INTEGER DEFAULT 0,
                    duration_s REAL    DEFAULT 0
                );

                -- Favorites
                CREATE TABLE IF NOT EXISTS favorites (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    filepath  TEXT NOT NULL UNIQUE,
                    added_at  REAL
                );

                -- Search history
                CREATE TABLE IF NOT EXISTS search_history (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    query       TEXT NOT NULL,
                    searched_at REAL
                );

                -- Settings
                CREATE TABLE IF NOT EXISTS settings (
                    key   TEXT PRIMARY KEY,
                    value TEXT
                );
            """)
        logger.info("Database v2 initialised at %s", self.db_path)

    # ── File upsert / bulk ──────────────────────────────────────────────────

    def upsert_file(self, info: Dict) -> None:
        # Ensure all binding parameters are present to avoid ProgrammingError
        full_info = {
            "filename":     None,
            "filepath":     None,
            "extension":    None,
            "file_type":    None,
            "size_bytes":   0,
            "created_at":   None,
            "modified_at":  None,
            "hash_md5":     None,
            "indexed_at":   None,
            "content_text": None,
            "word_count":   None,
            "line_count":   None,
            "page_count":   None,
            "width_px":     None,
            "height_px":    None,
            "duration_s":   None,
            "extra_meta":   None,
        }
        full_info.update(info)

        sql = """
            INSERT INTO files
                (filename, filepath, extension, file_type, size_bytes,
                 created_at, modified_at, hash_md5, indexed_at,
                 content_text, word_count, line_count, page_count,
                 width_px, height_px, duration_s, extra_meta)
            VALUES
                (:filename, :filepath, :extension, :file_type, :size_bytes,
                 :created_at, :modified_at, :hash_md5, :indexed_at,
                 :content_text, :word_count, :line_count, :page_count,
                 :width_px, :height_px, :duration_s, :extra_meta)
            ON CONFLICT(filepath) DO UPDATE SET
                filename     = excluded.filename,
                extension    = excluded.extension,
                file_type    = excluded.file_type,
                size_bytes   = excluded.size_bytes,
                created_at   = excluded.created_at,
                modified_at  = excluded.modified_at,
                hash_md5     = excluded.hash_md5,
                indexed_at   = excluded.indexed_at,
                content_text = excluded.content_text,
                word_count   = excluded.word_count,
                line_count   = excluded.line_count,
                page_count   = excluded.page_count,
                width_px     = excluded.width_px,
                height_px    = excluded.height_px,
                duration_s   = excluded.duration_s,
                extra_meta   = excluded.extra_meta
        """
        conn = self._get_connection()
        conn.execute(sql, full_info)
        conn.commit()

    def bulk_upsert(self, records: List[Dict]) -> None:
        if not records:
            return

        # Ensure all binding parameters are present in every record
        defaults = {
            "filename":     None,
            "filepath":     None,
            "extension":    None,
            "file_type":    None,
            "size_bytes":   0,
            "created_at":   None,
            "modified_at":  None,
            "hash_md5":     None,
            "indexed_at":   None,
            "content_text": None,
            "word_count":   None,
            "line_count":   None,
            "page_count":   None,
            "width_px":     None,
            "height_px":    None,
            "duration_s":   None,
            "extra_meta":   None,
        }

        full_records = []
        for r in records:
            item = defaults.copy()
            item.update(r)
            full_records.append(item)

        sql = """
            INSERT INTO files
                (filename, filepath, extension, file_type, size_bytes,
                 created_at, modified_at, hash_md5, indexed_at,
                 content_text, word_count, line_count, page_count,
                 width_px, height_px, duration_s, extra_meta)
            VALUES
                (:filename, :filepath, :extension, :file_type, :size_bytes,
                 :created_at, :modified_at, :hash_md5, :indexed_at,
                 :content_text, :word_count, :line_count, :page_count,
                 :width_px, :height_px, :duration_s, :extra_meta)
            ON CONFLICT(filepath) DO UPDATE SET
                filename     = excluded.filename,
                extension    = excluded.extension,
                file_type    = excluded.file_type,
                size_bytes   = excluded.size_bytes,
                created_at   = excluded.created_at,
                modified_at  = excluded.modified_at,
                hash_md5     = excluded.hash_md5,
                indexed_at   = excluded.indexed_at,
                content_text = excluded.content_text,
                word_count   = excluded.word_count,
                line_count   = excluded.line_count,
                page_count   = excluded.page_count,
                width_px     = excluded.width_px,
                height_px    = excluded.height_px,
                duration_s   = excluded.duration_s,
                extra_meta   = excluded.extra_meta
        """
        conn = self._get_connection()
        with conn:
            conn.executemany(sql, full_records)
        logger.debug("Bulk upserted %d records", len(records))

    def delete_file(self, filepath: str) -> None:
        conn = self._get_connection()
        with conn:
            conn.execute("DELETE FROM files WHERE filepath=?", (filepath,))

    def remove_missing_files(self) -> int:
        conn = self._get_connection()
        cursor = conn.execute("SELECT id, filepath FROM files")
        to_delete = [row["id"] for row in cursor if not os.path.exists(row["filepath"])]
        if to_delete:
            with conn:
                conn.execute(
                    f"DELETE FROM files WHERE id IN ({','.join('?'*len(to_delete))})",
                    to_delete,
                )
        return len(to_delete)

    # ── Search ──────────────────────────────────────────────────────────────

    def search(
        self,
        query: str = "",
        file_types: List[str] = None,
        extensions: List[str] = None,
        min_size: int = None,
        max_size: int = None,
        date_from: float = None,
        date_to: float = None,
        min_width: int = None,
        min_height: int = None,
        content_search: bool = True,
        sort_by: str = "relevance",
        limit: int = 500,
        offset: int = 0,
    ) -> List[sqlite3.Row]:
        """
        Unified search: FTS5 when content_search=True, else LIKE-based.
        Falls back to LIKE if FTS5 query fails (special chars etc.)
        """
        conn = self._get_connection()

        if query and content_search:
            try:
                return self._fts_search(
                    conn, query, file_types, extensions,
                    min_size, max_size, date_from, date_to,
                    min_width, min_height, sort_by, limit, offset
                )
            except Exception as e:
                logger.debug("FTS search fell back to LIKE: %s", e)

        return self._like_search(
            conn, query, file_types, extensions,
            min_size, max_size, date_from, date_to,
            min_width, min_height, sort_by, limit, offset
        )

    def _fts_search(self, conn, query, file_types, extensions,
                    min_size, max_size, date_from, date_to,
                    min_width, min_height, sort_by, limit, offset):
        """FTS5 ranked search — searches filename AND content_text."""
        safe_query = self._safe_fts_query(query)

        # Use 'f.' prefix so columns resolve to the JOINed files alias
        extra_conds, params = self._build_extra_conditions(
            file_types, extensions, min_size, max_size,
            date_from, date_to, min_width, min_height, prefix="f."
        )
        where_extra = ("AND " + " AND ".join(extra_conds)) if extra_conds else ""
        order = self._order_clause(sort_by, fts=True)

        sql = f"""
            SELECT f.*,
                   bm25(files_fts) AS fts_rank
            FROM files_fts
            JOIN files f ON files_fts.rowid = f.id
            WHERE files_fts MATCH ?
            {where_extra}
            ORDER BY {order}
            LIMIT ? OFFSET ?
        """
        return conn.execute(sql, [safe_query] + params + [limit, offset]).fetchall()

    def _like_search(self, conn, query, file_types, extensions,
                     min_size, max_size, date_from, date_to,
                     min_width, min_height, sort_by, limit, offset):
        """Fallback LIKE search."""
        conditions = []
        params: List = []

        if query:
            q = f"%{query}%"
            conditions.append(
                "(filename LIKE ? OR filepath LIKE ? OR content_text LIKE ? OR tags LIKE ?)"
            )
            params.extend([q, q, q, q])

        extra_conds, extra_params = self._build_extra_conditions(
            file_types, extensions, min_size, max_size,
            date_from, date_to, min_width, min_height
        )
        conditions.extend(extra_conds)
        params.extend(extra_params)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        order = self._order_clause(sort_by, fts=False)

        sql = f"""
            SELECT *, NULL AS fts_rank
            FROM files
            {where}
            ORDER BY {order}
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        return conn.execute(sql, params).fetchall()

    def _build_extra_conditions(self, file_types, extensions,
                                min_size, max_size, date_from, date_to,
                                min_width, min_height, prefix=""):
        """
        Build extra WHERE conditions.
        prefix: use 'f.' for JOINed FTS queries, '' for plain table queries.
        """
        conds = []
        params = []

        if file_types:
            ph = ",".join("?" * len(file_types))
            conds.append(f"{prefix}file_type IN ({ph})")
            params.extend(file_types)

        if extensions:
            ph = ",".join("?" * len(extensions))
            conds.append(f"{prefix}extension IN ({ph})")
            params.extend(extensions)

        if min_size is not None:
            conds.append(f"{prefix}size_bytes >= ?")
            params.append(min_size)

        if max_size is not None:
            conds.append(f"{prefix}size_bytes <= ?")
            params.append(max_size)

        if date_from is not None:
            conds.append(f"{prefix}modified_at >= ?")
            params.append(date_from)

        if date_to is not None:
            conds.append(f"{prefix}modified_at <= ?")
            params.append(date_to)

        if min_width is not None:
            conds.append(f"{prefix}width_px >= ?")
            params.append(min_width)

        if min_height is not None:
            conds.append(f"{prefix}height_px >= ?")
            params.append(min_height)

        return conds, params

    def _order_clause(self, sort_by: str, fts: bool = False) -> str:
        if fts and sort_by == "relevance":
            return "fts_rank ASC"      # lower bm25 = more relevant
        mapping = {
            "relevance": "modified_at DESC",
            "name":      "f.filename COLLATE NOCASE ASC",
            "size_desc": "f.size_bytes DESC",
            "size_asc":  "f.size_bytes ASC",
            "modified":  "f.modified_at DESC",
            "created":   "f.created_at DESC",
            "type":      "f.file_type ASC, f.filename ASC",
        }
        prefix = "f." if fts else ""
        # For non-FTS, strip the 'f.' prefix
        clause = mapping.get(sort_by, "modified_at DESC")
        if not fts:
            clause = clause.replace("f.", "")
        return clause

    @staticmethod
    def _safe_fts_query(query: str) -> str:
        """Escape special FTS5 characters and build a match expression."""
        # Remove chars that break FTS5
        safe = re.sub(r'[^\w\s\-*"]+', ' ', query, flags=re.UNICODE)
        words = safe.split()
        if not words:
            return '""'
        # Prefix match on each token (enables partial word matching)
        return " OR ".join(f'"{w}"*' if not w.endswith("*") else w for w in words)

    def get_total_count(self, query="", file_types=None, extensions=None,
                        min_size=None, max_size=None, date_from=None, date_to=None,
                        min_width=None, min_height=None, content_search=True) -> int:
        conn = self._get_connection()
        if query and content_search:
            try:
                safe_q = self._safe_fts_query(query)
                extra_conds, params = self._build_extra_conditions(
                    file_types, extensions, min_size, max_size,
                    date_from, date_to, min_width, min_height
                )
                where_extra = ("AND " + " AND ".join(extra_conds)) if extra_conds else ""
                sql = f"""
                    SELECT COUNT(*) FROM files_fts
                    JOIN files f ON files_fts.rowid = f.id
                    WHERE files_fts MATCH ? {where_extra}
                """
                return conn.execute(sql, [safe_q] + params).fetchone()[0]
            except Exception:
                pass

        # Fallback LIKE count — no alias prefix needed
        conditions, params = [], []
        if query:
            q = f"%{query}%"
            conditions.append(
                "(filename LIKE ? OR filepath LIKE ? OR content_text LIKE ?)"
            )
            params.extend([q, q, q])
        extra_conds, extra_params = self._build_extra_conditions(
            file_types, extensions, min_size, max_size,
            date_from, date_to, min_width, min_height, prefix=""
        )
        conditions.extend(extra_conds)
        params.extend(extra_params)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        return conn.execute(f"SELECT COUNT(*) FROM files {where}", params).fetchone()[0]

    # ── Smart suggestions ───────────────────────────────────────────────────

    def get_suggestions(self, prefix: str, limit: int = 10) -> List[str]:
        """Return filename suggestions for autocomplete."""
        if not prefix or len(prefix) < 2:
            return []
        conn = self._get_connection()
        q = f"{prefix}%"
        rows = conn.execute(
            "SELECT DISTINCT filename FROM files WHERE filename LIKE ? LIMIT ?",
            (q, limit)
        ).fetchall()
        return [r["filename"] for r in rows]

    def get_extension_suggestions(self, prefix: str) -> List[str]:
        conn = self._get_connection()
        q = f"{prefix}%"
        rows = conn.execute(
            "SELECT DISTINCT extension FROM files WHERE extension LIKE ? LIMIT 15",
            (q,)
        ).fetchall()
        return [r["extension"] for r in rows if r["extension"]]

    # ── Saved searches ──────────────────────────────────────────────────────

    def save_search(self, name: str, query: str, filters: dict = None):
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO saved_searches (name, query, filters, created_at) VALUES (?,?,?,?)",
                (name, query, json.dumps(filters or {}), datetime.now().timestamp())
            )

    def get_saved_searches(self) -> List[sqlite3.Row]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT * FROM saved_searches ORDER BY created_at DESC"
        ).fetchall()

    def delete_saved_search(self, sid: int):
        conn = self._get_connection()
        with conn:
            conn.execute("DELETE FROM saved_searches WHERE id=?", (sid,))

    # ── Tags ────────────────────────────────────────────────────────────────

    def add_tag(self, filepath: str, tag: str):
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO tags (filepath, tag) VALUES (?,?)",
                (filepath, tag.strip().lower())
            )
            # Update tags column on files table
            all_tags = self.get_tags(filepath)
            conn.execute(
                "UPDATE files SET tags=? WHERE filepath=?",
                (",".join(all_tags), filepath)
            )

    def get_tags(self, filepath: str) -> List[str]:
        conn = self._get_connection()
        rows = conn.execute("SELECT tag FROM tags WHERE filepath=?", (filepath,)).fetchall()
        return [r["tag"] for r in rows]

    def remove_tag(self, filepath: str, tag: str):
        conn = self._get_connection()
        with conn:
            conn.execute("DELETE FROM tags WHERE filepath=? AND tag=?", (filepath, tag))
            all_tags = self.get_tags(filepath)
            conn.execute(
                "UPDATE files SET tags=? WHERE filepath=?",
                (",".join(all_tags), filepath)
            )

    def get_all_tags(self) -> List[str]:
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT DISTINCT tag FROM tags ORDER BY tag"
        ).fetchall()
        return [r["tag"] for r in rows]

    # ── Duplicates ──────────────────────────────────────────────────────────

    def find_duplicates(self) -> List[Dict]:
        conn = self._get_connection()
        sql = """
            SELECT hash_md5, GROUP_CONCAT(filepath, '||') AS paths, COUNT(*) AS cnt
            FROM files
            WHERE hash_md5 IS NOT NULL AND hash_md5 != ''
            GROUP BY hash_md5
            HAVING cnt > 1
            ORDER BY cnt DESC
        """
        rows = conn.execute(sql).fetchall()
        return [
            {"hash": r["hash_md5"], "count": r["cnt"], "paths": r["paths"].split("||")}
            for r in rows
        ]

    # ── Stats ───────────────────────────────────────────────────────────────

    def get_stats(self) -> Dict:
        conn = self._get_connection()
        total      = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        total_size = conn.execute("SELECT SUM(size_bytes) FROM files").fetchone()[0] or 0
        by_type    = conn.execute(
            "SELECT file_type, COUNT(*) as cnt FROM files GROUP BY file_type ORDER BY cnt DESC"
        ).fetchall()
        indexed_content = conn.execute(
            "SELECT COUNT(*) FROM files WHERE content_text IS NOT NULL AND content_text != ''"
        ).fetchone()[0]
        return {
            "total_files":     total,
            "total_size":      total_size,
            "indexed_content": indexed_content,
            "by_type":         {r["file_type"]: r["cnt"] for r in by_type},
        }

    # ── Scan / search history / favorites / settings ────────────────────────

    def add_scan_history(self, path, file_count, duration):
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT INTO scan_history (path, scanned_at, file_count, duration_s) VALUES (?,?,?,?)",
                (path, datetime.now().timestamp(), file_count, duration)
            )

    def get_scan_history(self) -> List[sqlite3.Row]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT * FROM scan_history ORDER BY scanned_at DESC LIMIT 50"
        ).fetchall()

    def add_search_history(self, query: str):
        if not query.strip():
            return
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT INTO search_history (query, searched_at) VALUES (?,?)",
                (query, datetime.now().timestamp())
            )
            conn.execute(
                "DELETE FROM search_history WHERE id NOT IN "
                "(SELECT id FROM search_history ORDER BY searched_at DESC LIMIT 100)"
            )

    def get_search_history(self) -> List[str]:
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT DISTINCT query FROM search_history ORDER BY searched_at DESC LIMIT 30"
        ).fetchall()
        return [r["query"] for r in rows]

    def add_favorite(self, filepath):
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO favorites (filepath, added_at) VALUES (?,?)",
                (filepath, datetime.now().timestamp())
            )

    def remove_favorite(self, filepath):
        conn = self._get_connection()
        with conn:
            conn.execute("DELETE FROM favorites WHERE filepath=?", (filepath,))

    def get_favorites(self) -> List[str]:
        conn = self._get_connection()
        return [r["filepath"] for r in conn.execute(
            "SELECT filepath FROM favorites ORDER BY added_at DESC"
        ).fetchall()]

    def get_setting(self, key, default=None):
        conn = self._get_connection()
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        conn = self._get_connection()
        with conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value))
            )

    def close(self):
        conn = getattr(self._local, "connection", None)
        if conn:
            conn.close()
            self._local.connection = None


import re
