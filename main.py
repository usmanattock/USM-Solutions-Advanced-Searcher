"""
USM Solutions Advanced Searcher
Main Application Entry Point

Author  : USM Solutions
Version : 1.0.0
Python  : 3.9+
"""

import sys
import os
import threading
import logging
import tkinter as tk
import customtkinter as ctk
from pathlib import Path

# ── Ensure project root is on sys.path ────────────────────────────────────────
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ── Project imports ───────────────────────────────────────────────────────────
from utils.logger import setup_logging
setup_logging()
logger = logging.getLogger(__name__)

from core.database import DatabaseManager
from core.scanner  import ScanWorker
from core.watcher  import FileWatcher

from ui.theme          import COLORS, FONTS, APP_NAME, VERSION, SIDEBAR_WIDTH
from ui.splash         import SplashScreen
from ui.sidebar        import Sidebar
from ui.status_bar     import StatusBar
from ui.page_search    import SearchPage
from ui.page_dashboard import DashboardPage
from ui.page_duplicates import DuplicatesPage
from ui.page_favorites  import FavoritesPage, HistoryPage
from ui.page_settings   import SettingsPage


class USMApp(ctk.CTk):
    """Root application window."""

    def __init__(self):
        super().__init__()

        # ── CustomTkinter global config ──
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # ── Window ──
        self.title(APP_NAME)
        self.geometry("1400x860")
        self.minsize(1100, 680)
        self.configure(fg_color=COLORS["bg_darkest"])

        # ── Try to set taskbar icon ──
        try:
            icon_path = ROOT / "assets" / "icon.ico"
            if icon_path.exists():
                self.iconbitmap(str(icon_path))
        except Exception:
            pass

        # ── Core services ──
        self.db      = DatabaseManager()
        self._scanner: ScanWorker = None
        self._watcher = FileWatcher(self.db, self._on_watcher_event)

        # ── Build UI (hidden during splash) ──
        self.withdraw()
        self._build_ui()
        self._bind_shortcuts()

        # ── Splash then show ──
        self.after(100, self._show_splash)

    # ── Splash ─────────────────────────────────────────────────────────────

    def _show_splash(self):
        splash = SplashScreen(self, on_done=self._on_splash_done)

    def _on_splash_done(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        # Auto-start if enabled
        if self.settings_page.get_autostart():
            paths = self.settings_page.get_scan_paths()
            if paths:
                self._start_scan(paths, self.settings_page.get_compute_hashes())

    # ── UI Layout ──────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Status bar (bottom) ──
        self.status_bar = StatusBar(self)
        self.status_bar.pack(side="bottom", fill="x")

        # ── Sidebar (left) ──
        self.sidebar = Sidebar(self, on_navigate=self._navigate)
        self.sidebar.pack(side="left", fill="y")

        # ── Main content area ──
        self.content = ctk.CTkFrame(self, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.content.pack(side="left", fill="both", expand=True)

        # ── Pages ──
        self.search_page    = SearchPage(self.content, self.db, self.status_bar)
        self.dashboard_page = DashboardPage(self.content, self.db)
        self.dupes_page     = DuplicatesPage(self.content, self.db, self.status_bar)
        self.favorites_page = FavoritesPage(self.content, self.db, self.status_bar)
        self.history_page   = HistoryPage(self.content, self.db,
                                          on_search=self._search_from_history)
        self.settings_page  = SettingsPage(
            self.content, self.db,
            on_scan_start=self._start_scan,
            on_scan_pause=self._pause_scan,
            on_scan_resume=self._resume_scan,
            on_scan_stop=self._stop_scan,
        )

        self._pages = {
            "search":    self.search_page,
            "dashboard": self.dashboard_page,
            "duplicates": self.dupes_page,
            "favorites": self.favorites_page,
            "history":   self.history_page,
            "settings":  self.settings_page,
        }
        self._current_page = None
        self._navigate("search")

    # ── Navigation ─────────────────────────────────────────────────────────

    def _navigate(self, key, extra=None):
        if key == "filter" and extra:
            # Quick type filter from sidebar
            self._show_page("search")
            self.search_page.filter_by_type(extra)
            self.sidebar.set_page("search")
            return

        if key in self._pages:
            self._show_page(key)
            # Refresh dynamic pages
            if key == "dashboard":
                self.dashboard_page.refresh()
            elif key == "favorites":
                self.favorites_page.refresh()
            elif key == "history":
                self.history_page.refresh()
            elif key == "search":
                # Refresh search history in bar
                try:
                    hist = self.db.get_search_history()
                    self.search_page.search_bar.set_history(hist)
                except Exception:
                    pass

    def _show_page(self, key):
        if self._current_page:
            self._current_page.pack_forget()
        page = self._pages.get(key)
        if page:
            page.pack(fill="both", expand=True)
            self._current_page = page

    # ── Scanner integration ─────────────────────────────────────────────────

    def _start_scan(self, paths: list, compute_hashes: bool = False):
        if self._scanner and self._scanner.is_alive():
            self._scanner.stop()

        # Start watcher on paths
        index_content    = self.db.get_setting("index_content",    "False") == "True"
        extract_metadata = self.db.get_setting("extract_metadata", "False") == "True"
        self._watcher.watch(paths, index_content, extract_metadata)
        self.status_bar.set_watcher(True)

        # Create and launch scanner for each path
        # (sequentially: scan first path, then chain to next)
        self._scan_queue = list(paths)
        self._scan_hashes = compute_hashes
        self._scan_total_files = 0
        self._launch_next_scan()

    def _launch_next_scan(self):
        if not self._scan_queue:
            return
        path = self._scan_queue.pop(0)
        excl = set(self.settings_page.get_excluded_paths())

        index_content    = self.db.get_setting("index_content",    "False") == "True"
        extract_metadata = self.db.get_setting("extract_metadata", "False") == "True"
        self._scanner = ScanWorker(
            root_path=path,
            db=self.db,
            progress_cb=self._on_scan_progress,
            complete_cb=self._on_scan_complete,
            excluded_dirs=excl,
            compute_hashes=self._scan_hashes,
            index_content=index_content,
            extract_metadata=extract_metadata,
        )
        self.settings_page.scanner = self._scanner
        self._scanner.start()
        mode_hint = []
        if index_content:    mode_hint.append("content")
        if extract_metadata: mode_hint.append("metadata")
        hint = f" [{', '.join(mode_hint)}]" if mode_hint else " [fast mode]"
        self.status_bar.set_status(f"⚡ Scanning{hint}: {path}", COLORS["accent"])
        self.status_bar.show_progress()
        logger.info("Scan started: %s (content=%s, meta=%s)", path, index_content, extract_metadata)

    def _on_scan_progress(self, count: int, current_path: str):
        self.after(0, self._update_scan_ui, count, current_path)

    def _update_scan_ui(self, count: int, current_path: str):
        short = current_path[-60:] if len(current_path) > 60 else current_path
        self.status_bar.set_status(f"⚡ Indexed {count:,} files… {short}", COLORS["accent"])
        # Indeterminate progress
        self.status_bar.show_progress()

    def _on_scan_complete(self, count: int, duration: float):
        self._scan_total_files += count
        self.after(0, self._finish_scan_ui, count, duration)
        # Launch next path if any
        if self._scan_queue:
            self._launch_next_scan()

    def _finish_scan_ui(self, count: int, duration: float):
        self.status_bar.hide_progress()
        self.status_bar.set_status(
            f"✅ Scan complete — {count:,} files in {duration:.1f}s", COLORS["success"]
        )
        self.settings_page.scan_complete(count, duration)
        stats = self.db.get_stats()
        self.status_bar.set_count(0, stats["total_files"])

    def _pause_scan(self):
        if self._scanner:
            self._scanner.pause()
        self.status_bar.set_status("⏸ Scan paused", COLORS["warning"])

    def _resume_scan(self):
        if self._scanner:
            self._scanner.resume()
        self.status_bar.set_status("⚡ Scan resumed", COLORS["accent"])

    def _stop_scan(self):
        if self._scanner:
            self._scanner.stop()
        self._watcher.stop()
        self.status_bar.hide_progress()
        self.status_bar.set_watcher(False)
        self.status_bar.set_status("⏹ Scan stopped", COLORS["text_muted"])

    # ── Watcher callback ───────────────────────────────────────────────────

    def _on_watcher_event(self, action: str, path: str):
        self.after(0, self._handle_watcher_event, action, path)

    def _handle_watcher_event(self, action: str, path: str):
        fname = os.path.basename(path)
        msg = f"👁 Watcher: {action} → {fname}"
        self.status_bar.set_status(msg, COLORS["text_secondary"])
        stats = self.db.get_stats()
        self.status_bar.set_count(0, stats["total_files"])

    # ── History search ─────────────────────────────────────────────────────

    def _search_from_history(self, query: str):
        self._navigate("search")
        self.sidebar.set_page("search")
        self.search_page.search_bar.set_query(query)
        self.search_page._on_search(query, "all")

    # ── Keyboard shortcuts ─────────────────────────────────────────────────

    def _bind_shortcuts(self):
        self.bind("<Control-f>", lambda e: self._go_search())
        self.bind("<Control-d>", lambda e: self._navigate("dashboard"))
        self.bind("<Control-s>", lambda e: self._navigate("settings"))
        self.bind("<Control-h>", lambda e: self._navigate("history"))
        self.bind("<F5>",        lambda e: self._refresh_current())
        self.bind("<Escape>",    lambda e: self.search_page.search_bar._clear())

    def _go_search(self):
        self._navigate("search")
        self.search_page.search_bar.set_focus()

    def _refresh_current(self):
        if isinstance(self._current_page, DashboardPage):
            self._current_page.refresh()

    # ── Shutdown ───────────────────────────────────────────────────────────

    def refresh_theme(self):
        """Manually refresh pages that use non-CustomTkinter widgets."""
        for page in self._pages.values():
            if hasattr(page, "refresh_theme"):
                page.refresh_theme()
            # Also check nested components
            for child in page.winfo_children():
                if hasattr(child, "refresh_theme"):
                    child.refresh_theme()

    def on_closing(self):
        if self._scanner and self._scanner.is_alive():
            self._scanner.stop()
        self._watcher.stop()
        self.db.close()
        logger.info("Application closed")
        self.destroy()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    app = USMApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()


if __name__ == "__main__":
    main()
