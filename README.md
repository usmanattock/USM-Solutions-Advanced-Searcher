<div align="center">
  <img src="assets/icon.ico" alt="USM Solutions Logo" width="80" />
  <h1>USM Solutions Advanced Searcher</h1>
  <p><strong>Ultra-fast file indexing & search desktop application for Windows</strong></p>

  <p>
    <img src="https://img.shields.io/badge/python-3.9%2B-brightgreen?style=flat-square&logo=python" alt="Python 3.9+">
    <img src="https://img.shields.io/badge/version-1.0.0-blue?style=flat-square" alt="Version 1.0.0">
    <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-blue?style=flat-square&logo=windows" alt="Windows 10/11">
    <img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT License">
    <img src="https://img.shields.io/badge/UI-CustomTkinter-ff69b4?style=flat-square" alt="CustomTkinter">
    <img src="https://img.shields.io/badge/database-SQLite%20FTS5-orange?style=flat-square&logo=sqlite" alt="SQLite FTS5">
  </p>

  <br>
</div>

---

## 📌 Overview

**USM Solutions Advanced Searcher** is a powerful, enterprise-grade desktop file indexing and search engine built with Python. It recursively scans your drives and folders, indexes every file with metadata, content, and hash signatures, then lets you search through millions of files **instantly** with a rich, modern GUI.

Originally developed as an internal tool at **USM Solutions**, it's now open-source and free for everyone.

---

## ✨ Features

### 🔍 Instant Search
- Results appear **as you type** with debounced real-time search
- Smart autocomplete with fuzzy matching
- Search modes: **All**, **Filename**, **Content**, **Tags (#tag)**, **Extensions (@.pdf)**
- Advanced filters: file type, size range, date range, sort order
- Three view modes: **List**, **Grid** (thumbnails), **Split** (preview panel)

### 📁 Recursive Scanner
- Handles **500,000+ files** with stack-based `os.scandir()` (no recursion limits)
- **Content indexing** — extracts text from PDF, DOCX, XLSX, PPTX, TXT, code files, and more
- **Metadata extraction** — reads EXIF, document properties, and file metadata
- **Batch commits** — 500 records per DB insert for minimal I/O overhead
- Pause / Resume / Stop scan controls

### 🖼️ Media Previews
- **Image thumbnails** via Pillow with 300-item LRU in-memory cache + on-disk cache
- **Video first-frame** thumbnails via OpenCV
- Side preview panel with file info (size, dates, dimensions, metadata)

### 💾 Duplicate File Finder
- Groups duplicates by **MD5 / SHA256** hash
- 1-click deletion of unwanted duplicates
- Space-waste estimation

### 👁 Real-Time File Watcher
- Uses `watchdog` to monitor file system changes
- Automatically adds, removes, or updates the index on file create / delete / move / modify

### 📊 Dashboard
- Total files indexed and total size
- File-type breakdown with color-coded donut stats
- Drive usage overview
- Recent scan history & duration

### ⭐ Favorites & History
- Bookmark files for quick access
- Search history with 1-click re-run
- Quick-access sidebar categories

### ⬇ Export
- Export search results to **CSV**, **JSON**, or **TXT**

### 🎨 Modern UI
- **Dark & Light mode** with elegant color palette
- CustomTkinter-based responsive layout (1400×860 default)
- Keyboard shortcuts for power users
- Animated splash screen on startup

---

## 🖥️ Screenshots

> *Screenshots coming soon — build and run to see it in action!*

---

## 🚀 Quick Start

### Prerequisites
- **Python 3.9+**
- **Windows 10/11**

### Installation

```powershell
# Clone the repository
git clone https://github.com/YOUR_USERNAME/USM_Solutions_Advanced_Searcher.git
cd USM_Solutions_Advanced_Searcher

# Install dependencies
pip install -r requirements.txt
```

### Run

```powershell
python main.py
```

### First-Time Setup

1. Navigate to **Settings** (`Ctrl+S`)
2. Click **+ Add Folder** or **+ Add Drive** to select scan locations
3. (Optional) Enable **Content Indexing** or **Metadata Extraction** for deeper search
4. Click **▶ Start Scan**
5. Switch to **Search** (`Ctrl+F`) and start typing — results appear instantly

> 💡 **Tip:** For first-time scans of large drives, use **fast mode** (no content indexing) to build the initial index quickly. You can enable content indexing later.

---

## ⌨️ Keyboard Shortcuts

| Shortcut          | Action                   |
|-------------------|--------------------------|
| `Ctrl+F`          | Focus search bar         |
| `Ctrl+D`          | Open Dashboard           |
| `Ctrl+S`          | Open Settings            |
| `Ctrl+H`          | Open Search History      |
| `F5`              | Refresh current page     |
| `Escape`          | Clear search bar         |
| `Enter`           | Execute search           |
| `Double-click`    | Open file in OS          |
| `Right-click`     | Context menu             |

---

## 🧱 Project Structure

```
USM_Solutions_Advanced_Searcher/
├── main.py                    # Application entry point
├── requirements.txt           # Python dependencies
├── usm_searcher.spec          # PyInstaller build spec
├── version_info.txt           # Windows EXE metadata
│
├── core/                      # Core engine
│   ├── database.py            # SQLite manager with FTS5 full-text search
│   ├── scanner.py             # Recursive file scanner (stack-based)
│   ├── watcher.py             # Real-time watchdog file monitor
│   └── content_indexer.py     # Text extraction from PDF, DOCX, XLSX, etc.
│
├── ui/                        # Graphical user interface
│   ├── theme.py               # Colors, fonts, sizes, type icons
│   ├── splash.py              # Animated splash screen
│   ├── sidebar.py             # Navigation sidebar
│   ├── search_bar.py          # Smart search bar with autocomplete
│   ├── results_table.py       # Virtualized table for millions of results
│   ├── thumbnail_grid.py      # Thumbnail grid view
│   ├── preview_panel.py       # File preview + metadata panel
│   ├── status_bar.py          # Progress & status bar
│   ├── page_search.py         # Main search page
│   ├── page_dashboard.py      # Stats dashboard page
│   ├── page_duplicates.py     # Duplicate finder page
│   ├── page_favorites.py      # Favorites & history page
│   └── page_settings.py       # Settings page
│
├── utils/                     # Utilities
│   ├── thumbnails.py          # Image & video thumbnail generator
│   ├── exporter.py            # CSV / JSON / TXT exporter
│   └── logger.py              # Rotating file logger
│
├── assets/                    # Static assets (icon.ico, etc.)
├── database/                  # SQLite database (auto-created)
├── cache/                     # App cache (auto-created)
├── thumbnails/                # Thumbnail disk cache (auto-created)
└── logs/                      # Log files (auto-created)
```

---

## 🛠️ Tech Stack

| Technology               | Purpose                          |
|--------------------------|----------------------------------|
| **Python 3.9+**          | Core language                    |
| **CustomTkinter**        | Modern UI framework              |
| **SQLite (FTS5 + WAL)**  | Database & full-text search      |
| **Pillow (PIL)**         | Image thumbnails & processing    |
| **OpenCV**               | Video first-frame capture        |
| **watchdog**             | Real-time file system monitoring |
| **PyInstaller**          | EXE packaging                    |

---

## 🗄️ Database Schema

The index uses **SQLite with WAL mode** for concurrent read/write and **FTS5** for full-text search.

```sql
-- Main file index
CREATE TABLE files (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    filename    TEXT NOT NULL,
    filepath    TEXT NOT NULL UNIQUE,
    extension   TEXT,
    file_type   TEXT,
    size_bytes  INTEGER DEFAULT 0,
    created_at  REAL,
    modified_at REAL,
    hash_md5    TEXT,
    hash_sha256 TEXT,
    indexed_at  REAL
);

-- Optimized indexes for sub-millisecond search
CREATE INDEX idx_filename   ON files(filename COLLATE NOCASE);
CREATE INDEX idx_extension  ON files(extension COLLATE NOCASE);
CREATE INDEX idx_filepath   ON files(filepath);
CREATE INDEX idx_file_type  ON files(file_type);
CREATE INDEX idx_modified   ON files(modified_at);
CREATE INDEX idx_size       ON files(size_bytes);

-- Full-text search virtual table
CREATE VIRTUAL TABLE files_fts USING fts5(
    filename, content, filepath, tokenize='porter unicode61'
);
```

---

## 📦 Building EXE (Standalone)

Use PyInstaller to build a single portable `.exe`:

```powershell
pip install pyinstaller
pyinstaller usm_searcher.spec
```

The output will be at:
```
dist/USM_Solutions_Advanced_Searcher.exe
```

> **Note:** Place `assets/icon.ico` before building for a custom taskbar icon.

---

## ⚡ Performance

- **Batch processing:** 500 records per commit — minimizes SQLite I/O
- **WAL mode:** Concurrent reads and writes with zero locking
- **Thread-local connections:** Each thread gets its own SQLite connection
- **Thumbnail cache:** 300-item LRU in-memory + on-disk PNG cache
- **Lazy pagination:** Only 200 rows loaded per page — handles millions of results
- **Generator walk:** Stack-based `os.scandir()` avoids Python recursion limits
- **Hash limit:** Files >50 MB are skipped for MD5 hashing

---

## 📄 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

## 👥 Author

**USM Solutions** — Built with ❤️ for the developer community.

- GitHub: [@your-username](https://github.com/YOUR_USERNAME)
- Website: [usmsolutions.com](https://usmsolutions.com)

---

## 🤝 Contributing

Contributions, issues, and feature requests are welcome!

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 🙏 Acknowledgments

- [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) — Modern UI widgets for Tkinter
- [watchdog](https://github.com/gorakhargosh/watchdog) — Python filesystem monitoring
- [Pillow](https://python-pillow.org/) — Python Imaging Library
- [OpenCV](https://opencv.org/) — Computer vision library
