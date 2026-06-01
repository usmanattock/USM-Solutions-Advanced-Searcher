"""
Search Page v2 - Multi-view, advanced filters, enterprise UX
USM Solutions Advanced Searcher
"""

import os
import threading
import tkinter as tk
import customtkinter as ctk
from datetime import datetime
from tkinter import filedialog, messagebox
from typing import List, Optional

from ui.theme import COLORS, FONTS, PAGE_SIZE, TYPE_ICONS
from ui.search_bar import SmartSearchBar
from ui.results_table import ResultsTable
from ui.thumbnail_grid import ThumbnailGrid
from ui.preview_panel import PreviewPanel
from utils.exporter import export_csv, export_json, export_txt


VIEW_MODES = ["☰ List", "⊞ Grid", "◫ Split"]


class SearchPage(ctk.CTkFrame):
    """Advanced search page with multiple view modes and smart filters."""

    FILE_TYPES = ["All Types", "Image", "Video", "Audio", "Document",
                  "Archive", "Executable", "Code", "Font", "Database", "3D", "Other"]

    SIZE_OPTS = ["Any Size", ">1 MB", ">10 MB", ">100 MB", ">1 GB", "<1 MB", "<100 KB"]

    DATE_OPTS = ["Any Date", "Today", "Last 7 Days", "Last 30 Days",
                 "Last 3 Months", "Last Year"]

    SORT_OPTS = ["relevance", "name", "modified", "created", "size_desc", "size_asc", "type"]
    SORT_LABELS = ["Relevance", "Name A-Z", "Modified ↓", "Created ↓",
                   "Size ↓ (Large)", "Size ↑ (Small)", "Type"]

    def __init__(self, master, db, status_bar, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self.status_bar = status_bar

        self._query = ""
        self._mode  = "all"
        self._page  = 0
        self._total = 0
        self._results: List = []
        self._view  = "☰ List"
        self._active_filter_type: Optional[str] = None
        self._filters_expanded = False

        self._build()

    # ────────────────────────── BUILD ──────────────────────────────────────

    def _build(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)

        # ── Row 0: Smart search bar ──
        bar_frame = ctk.CTkFrame(self, fg_color=COLORS["bg_darkest"], corner_radius=0)
        bar_frame.grid(row=0, column=0, sticky="ew")
        bar_frame.columnconfigure(0, weight=1)

        self.search_bar = SmartSearchBar(
            bar_frame,
            on_search=self._on_search,
            on_clear=self._on_clear,
            db=self.db,
        )
        self.search_bar.grid(row=0, column=0, sticky="ew", padx=14, pady=10)

        # ── Row 1: Toolbar (views + filters toggle + sort) ──
        self._build_toolbar()

        # ── Row 2: Collapsible advanced filters ──
        self._adv_frame = ctk.CTkFrame(
            self, fg_color=COLORS["bg_darkest"], corner_radius=0
        )
        self._adv_frame.grid(row=2, column=0, sticky="ew")
        self._adv_frame.grid_remove()
        self._build_adv_filters()

        # ── Row 3: Content area ──
        self._content = ctk.CTkFrame(self, fg_color="transparent")
        self._content.grid(row=3, column=0, sticky="nsew")
        self._content.columnconfigure(0, weight=1)
        self._content.rowconfigure(0, weight=1)

        # Onboarding banner
        self._banner = self._make_banner()

        # Paned (table + preview)
        from ui.theme import get_color
        self._paned = tk.PanedWindow(
            self._content, orient="horizontal",
            bg=get_color("bg_dark"), sashwidth=4,
            sashrelief="flat", sashpad=0, handlesize=0,
        )
        self._paned.grid(row=0, column=0, sticky="nsew")
        self._paned.grid_remove()

        self.table = ResultsTable(
            self._paned,
            on_select=self._on_row_select,
            on_double_click=self._on_row_dbl,
            on_favorite=self._on_favorite,
            on_delete=self._on_delete,
        )
        self._paned.add(self.table, stretch="always", minsize=380)

        self.preview = PreviewPanel(self._paned)
        self._paned.add(self.preview, minsize=260, width=280)

        # Grid view
        self._grid_view = ThumbnailGrid(
            self._content,
            on_select=self._on_row_select,
            on_double_click=self._on_row_dbl,
        )
        self._grid_view.grid(row=0, column=0, sticky="nsew")
        self._grid_view.grid_remove()

        # ── Row 4: Pagination / status ──
        self._build_pagination()

        self._show_banner(True)

    def refresh_theme(self):
        """Update colors of non-CustomTkinter components."""
        from ui.theme import get_color
        bg = get_color("bg_dark")
        self._paned.configure(bg=bg)
        
        # Propagation to standard ctk widgets is mostly automatic, 
        # but we call manual refresh on our complex children.
        if hasattr(self, "search_bar") and hasattr(self.search_bar, "refresh_theme"):
            self.search_bar.refresh_theme()
        if hasattr(self, "table") and hasattr(self.table, "refresh_theme"):
            self.table.refresh_theme()
        if hasattr(self, "preview") and hasattr(self.preview, "refresh_theme"):
            self.preview.refresh_theme()
        if hasattr(self, "_grid_view") and hasattr(self._grid_view, "refresh_theme"):
            self._grid_view.refresh_theme()

    def _build_toolbar(self):
        tb = ctk.CTkFrame(self, fg_color=COLORS["bg_darkest"], corner_radius=0, height=44)
        tb.grid(row=1, column=0, sticky="ew")

        # View mode buttons
        view_lf = ctk.CTkFrame(tb, fg_color="transparent")
        view_lf.pack(side="left", padx=14, pady=6)

        self._view_var = tk.StringVar(value="☰ List")
        ctk.CTkSegmentedButton(
            view_lf,
            values=VIEW_MODES,
            variable=self._view_var,
            fg_color=COLORS["bg_card"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_card"],
            unselected_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=("Segoe UI", 9, "bold"),
            height=32,
            command=self._on_view_change,
        ).pack()

        # Filter toggle
        self._filter_btn = ctk.CTkButton(
            tb, text="⚡ Filters", width=90, height=32,
            fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_secondary"], font=("Segoe UI", 9, "bold"),
            corner_radius=8, command=self._toggle_filters,
        )
        self._filter_btn.pack(side="left", padx=6, pady=6)

        # Sort
        ctk.CTkLabel(tb, text="Sort:", font=FONTS["small"],
                     text_color=COLORS["text_muted"]).pack(side="left", padx=(12, 3))
        self._sort_var = tk.StringVar(value="Relevance")
        ctk.CTkOptionMenu(
            tb,
            values=self.SORT_LABELS,
            variable=self._sort_var,
            fg_color=COLORS["bg_card"],
            button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["accent"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_text_color=COLORS["text_primary"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"],
            width=130, height=32,
            command=lambda _: self._run_search(),
        ).pack(side="left", padx=4, pady=6)

        # Export
        ctk.CTkButton(
            tb, text="⬇ Export", width=80, height=32,
            fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_secondary"], font=FONTS["small"],
            corner_radius=8, command=self._export_menu,
        ).pack(side="right", padx=14, pady=6)

        # Result count label
        self._result_lbl = ctk.CTkLabel(
            tb, text="", font=FONTS["small"], text_color=COLORS["text_muted"]
        )
        self._result_lbl.pack(side="right", padx=8)

    def _build_adv_filters(self):
        row = ctk.CTkFrame(self._adv_frame, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=8)

        def lbl(parent, text):
            ctk.CTkLabel(parent, text=text, font=FONTS["small"],
                         text_color=COLORS["text_muted"]).pack(side="left", padx=(10, 3))

        # Type
        lbl(row, "Type:")
        self._type_var = tk.StringVar(value="All Types")
        ctk.CTkOptionMenu(
            row, values=self.FILE_TYPES, variable=self._type_var,
            fg_color=COLORS["bg_card"], button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["accent"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_text_color=COLORS["text_primary"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"], width=110, height=30,
            command=lambda _: self._run_search(),
        ).pack(side="left", padx=4)

        # Extension
        lbl(row, "Ext:")
        self._ext_var = tk.StringVar()
        ctk.CTkEntry(
            row, textvariable=self._ext_var,
            placeholder_text=".pdf .mp4…",
            width=90, height=30,
            fg_color=COLORS["bg_card"], border_color=COLORS["border"],
            text_color=COLORS["text_primary"], font=FONTS["small"],
        ).pack(side="left", padx=4)
        self._ext_var.trace_add("write", lambda *_: self._run_search())

        # Size
        lbl(row, "Size:")
        self._size_var = tk.StringVar(value="Any Size")
        ctk.CTkOptionMenu(
            row, values=self.SIZE_OPTS, variable=self._size_var,
            fg_color=COLORS["bg_card"], button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["accent"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_text_color=COLORS["text_primary"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"], width=110, height=30,
            command=lambda _: self._run_search(),
        ).pack(side="left", padx=4)

        # Date
        lbl(row, "Date:")
        self._date_var = tk.StringVar(value="Any Date")
        ctk.CTkOptionMenu(
            row, values=self.DATE_OPTS, variable=self._date_var,
            fg_color=COLORS["bg_card"], button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["accent"],
            dropdown_fg_color=COLORS["bg_card"],
            dropdown_text_color=COLORS["text_primary"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"], width=120, height=30,
            command=lambda _: self._run_search(),
        ).pack(side="left", padx=4)

        # Content search toggle
        self._content_search_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            row, text="Search inside files",
            variable=self._content_search_var,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            checkmark_color="white",
            font=FONTS["small"], text_color=COLORS["text_secondary"],
            width=20, height=20,
            command=self._run_search,
        ).pack(side="left", padx=(14, 4))

        # Reset
        ctk.CTkButton(
            row, text="✕ Reset", width=70, height=28,
            fg_color="transparent", hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_muted"], font=FONTS["small"],
            command=self._reset_filters,
        ).pack(side="right", padx=4)

    def _build_pagination(self):
        pg = ctk.CTkFrame(self, fg_color=COLORS["bg_darkest"], corner_radius=0, height=36)
        pg.grid(row=4, column=0, sticky="ew")

        self._prev_btn = ctk.CTkButton(
            pg, text="◀ Prev", width=70, height=28,
            fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"], font=FONTS["small"],
            corner_radius=6, command=self._prev_page,
        )
        self._prev_btn.pack(side="left", padx=14, pady=4)

        self._page_lbl = ctk.CTkLabel(
            pg, text="Page 1 / 1", font=FONTS["small"],
            text_color=COLORS["text_secondary"]
        )
        self._page_lbl.pack(side="left", padx=8)

        self._next_btn = ctk.CTkButton(
            pg, text="Next ▶", width=70, height=28,
            fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"], font=FONTS["small"],
            corner_radius=6, command=self._next_page,
        )
        self._next_btn.pack(side="left", padx=4, pady=4)

    def _make_banner(self):
        banner = ctk.CTkFrame(
            self._content, fg_color=COLORS["bg_card"], corner_radius=0
        )
        banner.grid(row=0, column=0, sticky="nsew")
        banner.columnconfigure(0, weight=1)
        banner.rowconfigure(0, weight=1)

        inner = ctk.CTkFrame(banner, fg_color="transparent")
        inner.grid(row=0, column=0)

        ctk.CTkLabel(inner, text="⚡", font=("Segoe UI Emoji", 52),
                     text_color=COLORS["accent"]).pack(pady=(0, 6))
        ctk.CTkLabel(inner, text="No files indexed yet",
                     font=("Segoe UI", 18, "bold"),
                     text_color=COLORS["text_primary"]).pack()
        ctk.CTkLabel(
            inner,
            text="Go to  ⚙️ Settings  →  Add Folder  →  ▶ Start Scan\n"
                 "Then come back and search instantly.",
            font=("Segoe UI", 11), text_color=COLORS["text_secondary"],
            justify="center",
        ).pack(pady=(8, 16))

        steps_frame = ctk.CTkFrame(inner, fg_color=COLORS["bg_darkest"], corner_radius=10)
        steps_frame.pack(pady=(0, 20), padx=20)
        for num, desc in [
            ("1", "Click ⚙️ Settings in the sidebar"),
            ("2", "Click + Add Folder and choose a drive or folder"),
            ("3", "Click ▶ Start Scan — watch the counter grow"),
            ("4", "Return here and type anything to search!"),
        ]:
            r = ctk.CTkFrame(steps_frame, fg_color="transparent")
            r.pack(fill="x", padx=20, pady=5)
            ctk.CTkLabel(r, text=num, font=("Segoe UI", 10, "bold"),
                         fg_color=COLORS["accent"], text_color="white",
                         width=24, height=24, corner_radius=12).pack(side="left", padx=(0, 10))
            ctk.CTkLabel(r, text=desc, font=("Segoe UI", 10),
                         text_color=COLORS["text_secondary"], anchor="w").pack(side="left")

        ctk.CTkButton(
            inner, text="⚙️  Open Settings", height=40, width=180,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=("Segoe UI", 11, "bold"), corner_radius=10,
            command=self._go_to_settings,
        ).pack(pady=(0, 30))

        return banner

    # ────────────────────────── SEARCH ─────────────────────────────────────

    def _on_search(self, query: str, mode: str):
        self._query = query
        self._mode  = mode
        self._page  = 0
        if query:
            self.db.add_search_history(query)
        self._run_search()

    def _on_clear(self):
        self._query = ""
        self._mode  = "all"
        self._active_filter_type = None
        self._page  = 0
        self._run_search()

    def _run_search(self):
        threading.Thread(target=self._do_search, daemon=True).start()

    def _do_search(self):
        query = self._query
        mode  = self._mode

        # Derive filter params
        type_val = self._type_var.get() if hasattr(self, "_type_var") else "All Types"
        ext_raw  = self._ext_var.get().strip() if hasattr(self, "_ext_var") else ""
        size_val = self._size_var.get() if hasattr(self, "_size_var") else "Any Size"
        date_val = self._date_var.get() if hasattr(self, "_date_var") else "Any Date"
        content_search = (
            self._content_search_var.get()
            if hasattr(self, "_content_search_var") else True
        )

        file_types = None
        if self._active_filter_type:
            file_types = [self._active_filter_type]
        elif type_val != "All Types":
            file_types = [type_val]

        extensions = None
        if ext_raw:
            extensions = [
                e if e.startswith(".") else f".{e}"
                for e in ext_raw.replace(",", " ").split()
            ]

        # Handle tag mode
        if mode == "tag":
            file_types = None
            extensions = None

        min_size, max_size = self._parse_size(size_val)
        date_from = self._parse_date(date_val)

        sort_label = self._sort_var.get() if hasattr(self, "_sort_var") else "Relevance"
        sort_by = self.SORT_OPTS[self.SORT_LABELS.index(sort_label)] \
            if sort_label in self.SORT_LABELS else "relevance"

        cs = content_search and mode in ("all", "content")

        try:
            total = self.db.get_total_count(
                query=query, file_types=file_types, extensions=extensions,
                min_size=min_size, max_size=max_size,
                date_from=date_from, content_search=cs,
            )
            rows = self.db.search(
                query=query, file_types=file_types, extensions=extensions,
                min_size=min_size, max_size=max_size,
                date_from=date_from, content_search=cs,
                sort_by=sort_by,
                limit=PAGE_SIZE, offset=self._page * PAGE_SIZE,
            )
        except Exception as e:
            rows, total = [], 0

        self._total   = total
        self._results = list(rows)
        self.after(0, self._update_ui, self._results, total)

    def _update_ui(self, rows, total):
        stats    = self.db.get_stats()
        db_total = stats["total_files"]

        if db_total == 0:
            self._show_banner(True)
            self.status_bar.set_status(
                "⚠️  No files indexed yet — go to Settings to add folders",
                COLORS["warning"],
            )
            return

        self._show_banner(False)

        if self._view == "⊞ Grid":
            self._grid_view.load_rows(rows)
        else:
            self.table.load_rows(rows)

        total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        pg = self._page + 1
        self._page_lbl.configure(text=f"Page {pg} / {total_pages}")
        self._prev_btn.configure(state="normal" if self._page > 0 else "disabled")
        self._next_btn.configure(state="normal" if pg < total_pages else "disabled")

        if total == 0 and self._query:
            self._result_lbl.configure(text=f'No results for "{self._query}"')
            self.status_bar.set_status(
                f'No results for "{self._query}" — try a different term or Search Inside Files',
                COLORS["warning"],
            )
        else:
            self._result_lbl.configure(
                text=f"{total:,} found  |  {len(rows)} shown"
            )
            self.status_bar.set_count(total, db_total)
            if self._query:
                cs = stats.get("indexed_content", 0)
                self.status_bar.set_status(
                    f'🔍 "{self._query}" → {total:,} results  '
                    f'({cs:,} files have searchable content)',
                    COLORS["accent"],
                )

    # ────────────────────────── VIEW MODES ─────────────────────────────────

    def _on_view_change(self, mode: str):
        self._view = mode
        self._apply_view()
        if self._results:
            if mode == "⊞ Grid":
                self._grid_view.load_rows(self._results)
            else:
                self.table.load_rows(self._results)

    def _apply_view(self):
        view = self._view
        if view == "☰ List":
            self._paned.grid()
            self._grid_view.grid_remove()
        elif view == "⊞ Grid":
            self._paned.grid_remove()
            self._grid_view.grid()
        elif view == "◫ Split":
            self._paned.grid()
            self._grid_view.grid_remove()

    def _show_banner(self, show: bool):
        if show:
            self._banner.grid()
            self._paned.grid_remove()
            self._grid_view.grid_remove()
        else:
            self._banner.grid_remove()
            self._apply_view()

    # ────────────────────────── FILTERS ────────────────────────────────────

    def _toggle_filters(self):
        self._filters_expanded = not self._filters_expanded
        if self._filters_expanded:
            self._adv_frame.grid()
            self._filter_btn.configure(
                text="⚡ Filters ▲", fg_color=COLORS["accent"],
                text_color="white",
            )
        else:
            self._adv_frame.grid_remove()
            self._filter_btn.configure(
                text="⚡ Filters", fg_color=COLORS["bg_card"],
                text_color=COLORS["text_secondary"],
            )

    def _reset_filters(self):
        if hasattr(self, "_type_var"):   self._type_var.set("All Types")
        if hasattr(self, "_ext_var"):    self._ext_var.set("")
        if hasattr(self, "_size_var"):   self._size_var.set("Any Size")
        if hasattr(self, "_date_var"):   self._date_var.set("Any Date")
        self._active_filter_type = None
        self._run_search()

    # ────────────────────────── HELPERS ────────────────────────────────────

    def _parse_size(self, val):
        m = {
            ">1 MB":    (1024**2, None),
            ">10 MB":   (10*1024**2, None),
            ">100 MB":  (100*1024**2, None),
            ">1 GB":    (1024**3, None),
            "<1 MB":    (None, 1024**2),
            "<100 KB":  (None, 100*1024),
        }
        return m.get(val, (None, None))

    def _parse_date(self, val):
        from datetime import datetime, timedelta
        now = datetime.now()
        m = {
            "Today":        (now - timedelta(days=1)).timestamp(),
            "Last 7 Days":  (now - timedelta(days=7)).timestamp(),
            "Last 30 Days": (now - timedelta(days=30)).timestamp(),
            "Last 3 Months":(now - timedelta(days=90)).timestamp(),
            "Last Year":    (now - timedelta(days=365)).timestamp(),
        }
        return m.get(val, None)

    def _go_to_settings(self):
        w = self.master
        for _ in range(6):
            if hasattr(w, "_navigate"):
                w._navigate("settings")
                w.sidebar.set_page("settings")
                return
            w = getattr(w, "master", None)
            if not w:
                break

    def filter_by_type(self, file_type: str):
        self._active_filter_type = file_type
        if hasattr(self, "_type_var"):
            self._type_var.set("All Types")
        self._page = 0
        self.status_bar.set_status(f"🔖 Filtered by type: {file_type}")
        self._run_search()

    # ────────────────────────── ROW EVENTS ─────────────────────────────────

    def _on_row_select(self, row):
        self.preview.show_file(row, db=self.db)

    def _on_row_dbl(self, row):
        try:
            os.startfile(row["filepath"])
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _on_favorite(self, row):
        self.db.add_favorite(row["filepath"])
        self.status_bar.set_status(
            f"⭐ Favorited: {row['filename']}", COLORS["accent4"])

    def _on_delete(self, row):
        self.db.delete_file(row["filepath"])
        self.status_bar.set_status(
            f"🗑️ Deleted: {row['filename']}", COLORS["danger"])

    # ────────────────────────── PAGINATION ─────────────────────────────────

    def _next_page(self):
        total_pages = max(1, (self._total + PAGE_SIZE - 1) // PAGE_SIZE)
        if self._page + 1 < total_pages:
            self._page += 1
            self._run_search()

    def _prev_page(self):
        if self._page > 0:
            self._page -= 1
            self._run_search()

    # ────────────────────────── EXPORT ─────────────────────────────────────

    def _export_menu(self):
        if not self._results:
            messagebox.showinfo("No Results", "Run a search first.")
            return
        from ui.theme import get_color
        menu = tk.Menu(self, tearoff=0,
                       bg=get_color("bg_card"), fg=get_color("text_primary"),
                       activebackground=get_color("accent"),
                       activeforeground="white",
                       font=("Segoe UI", 10))
        menu.add_command(label="📊 Export CSV",  command=lambda: self._export("csv"))
        menu.add_command(label="📋 Export JSON", command=lambda: self._export("json"))
        menu.add_command(label="📝 Export TXT",  command=lambda: self._export("txt"))
        menu.post(self.winfo_rootx() + 10, self.winfo_rooty() + 120)

    def _export(self, fmt):
        filetypes = {
            "csv":  [("CSV", "*.csv")],
            "json": [("JSON", "*.json")],
            "txt":  [("Text", "*.txt")],
        }
        path = filedialog.asksaveasfilename(
            defaultextension=f".{fmt}",
            filetypes=filetypes[fmt],
            title=f"Export as {fmt.upper()}",
        )
        if not path:
            return
        fn = {"csv": export_csv, "json": export_json, "txt": export_txt}[fmt]
        if fn(self._results, path):
            self.status_bar.set_status(
                f"✅ Exported {len(self._results):,} records → {path}",
                COLORS["success"],
            )
