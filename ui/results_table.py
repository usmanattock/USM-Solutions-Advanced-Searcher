"""
Results Table with sorting, context menu, and lazy pagination
USM Solutions Advanced Searcher
"""

import os
import subprocess
import tkinter as tk
import customtkinter as ctk
from datetime import datetime
from tkinter import ttk, messagebox
from typing import Callable, List, Optional

from ui.theme import COLORS, FONTS, ROW_HEIGHT, PAGE_SIZE, TYPE_COLORS, TYPE_ICONS


def _fmt_size(b):
    if b is None:
        return "—"
    for unit in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.0f} {unit}"
        b /= 1024
    return f"{b:.1f} TB"


def _fmt_ts(ts):
    if not ts:
        return "—"
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ts)


class ResultsTable(ctk.CTkFrame):
    """High-performance results table using ttk.Treeview."""

    COLUMNS = [
        ("filename",    "Name",          260),
        ("file_type",   "Type",          80),
        ("extension",   "Ext",           55),
        ("size_bytes",  "Size",          80),
        ("modified_at", "Modified",      130),
        ("filepath",    "Path",          380),
    ]

    def __init__(self, master,
                 on_select: Callable = None,
                 on_double_click: Callable = None,
                 on_favorite: Callable = None,
                 on_delete: Callable = None,
                 **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.on_select = on_select or (lambda r: None)
        self.on_double_click = on_double_click or (lambda r: None)
        self.on_favorite = on_favorite or (lambda r: None)
        self.on_delete = on_delete or (lambda r: None)

        self._rows: List = []
        self._sort_col: Optional[str] = None
        self._sort_asc = True

        self._build()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        self._apply_style()

        # Scrollbars
        vsb = ttk.Scrollbar(self, orient="vertical")
        hsb = ttk.Scrollbar(self, orient="horizontal")

        self.tree = ttk.Treeview(
            self,
            columns=[c[0] for c in self.COLUMNS],
            show="headings",
            style="USM.Treeview",
            yscrollcommand=vsb.set,
            xscrollcommand=hsb.set,
            selectmode="browse",
        )
        vsb.configure(command=self.tree.yview)
        hsb.configure(command=self.tree.xview)

        for col_id, col_name, col_width in self.COLUMNS:
            self.tree.heading(
                col_id, text=col_name,
                command=lambda c=col_id: self._on_sort(c)
            )
            self.tree.column(col_id, width=col_width, minwidth=40, stretch=(col_id == "filepath"))

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", self._on_dbl)
        self.tree.bind("<Button-3>", self._show_context_menu)

        # Context menu
        self._ctx = tk.Menu(self, tearoff=0,
                            bg=ctk.ThemeManager.theme["CTkFrame"]["fg_color"][1] if not isinstance(COLORS["bg_card"], tuple) else COLORS["bg_card"][1],
                            fg=COLORS["text_primary"][1] if isinstance(COLORS["text_primary"], tuple) else COLORS["text_primary"],
                            activebackground=COLORS["accent"][1] if isinstance(COLORS["accent"], tuple) else COLORS["accent"],
                            activeforeground="white",
                            font=("Segoe UI", 10))
        self._ctx.add_command(label="📂  Open File",           command=self._ctx_open)
        self._ctx.add_command(label="📁  Open Containing Folder", command=self._ctx_open_folder)
        self._ctx.add_command(label="📋  Copy Path",           command=self._ctx_copy_path)
        self._ctx.add_separator()
        self._ctx.add_command(label="⭐  Add to Favorites",    command=self._ctx_favorite)
        self._ctx.add_separator()
        self._ctx.add_command(label="🗑️  Delete File",         command=self._ctx_delete)

    def _apply_style(self):
        style = ttk.Style()
        # Use a fresh style name or reconfigure
        mode = 0 if ctk.get_appearance_mode() == "Light" else 1
        
        def c(key):
            val = COLORS.get(key)
            return val[mode] if isinstance(val, tuple) else val

        style.theme_use("clam")
        style.configure(
            "USM.Treeview",
            background=c("bg_card"),
            foreground=c("text_primary"),
            fieldbackground=c("bg_card"),
            borderwidth=0,
            rowheight=ROW_HEIGHT,
            font=("Segoe UI", 10),
        )
        style.configure(
            "USM.Treeview.Heading",
            background=c("bg_dark"),
            foreground=c("text_secondary"),
            borderwidth=0,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "USM.Treeview",
            background=[("selected", c("table_selected"))],
            foreground=[("selected", c("text_primary"))],
        )
        style.map(
            "USM.Treeview.Heading",
            background=[("active", c("bg_hover"))],
        )
        
        if hasattr(self, "tree"):
            self.tree.tag_configure("even", background=c("table_row_even"))
            self.tree.tag_configure("odd",  background=c("table_row_odd"))
            
            # Update context menu
            self._ctx.configure(
                bg=c("bg_card"),
                fg=c("text_primary"),
                activebackground=c("accent")
            )

    def refresh_theme(self):
        self._apply_style()

    # ── Public API ─────────────────────────────────────────────────────────

    def load_rows(self, rows: List):
        self._rows = list(rows)
        self._render()

    def clear(self):
        self._rows.clear()
        self.tree.delete(*self.tree.get_children())

    def get_selected_row(self) -> Optional[dict]:
        sel = self.tree.selection()
        if not sel:
            return None
        item = self.tree.item(sel[0])
        return item.get("values")

    # ── Internal rendering ─────────────────────────────────────────────────

    def _render(self):
        self.tree.delete(*self.tree.get_children())
        for i, row in enumerate(self._rows):
            tag = "even" if i % 2 == 0 else "odd"
            icon = TYPE_ICONS.get(row["file_type"], "📁")
            self.tree.insert(
                "", "end",
                iid=str(i),
                values=(
                    f"{icon} {row['filename']}",
                    row["file_type"] or "Other",
                    row["extension"] or "—",
                    _fmt_size(row["size_bytes"]),
                    _fmt_ts(row["modified_at"]),
                    row["filepath"],
                ),
                tags=(tag,),
            )

    # ── Sorting ────────────────────────────────────────────────────────────

    def _on_sort(self, col):
        if self._sort_col == col:
            self._sort_asc = not self._sort_asc
        else:
            self._sort_col = col
            self._sort_asc = True

        reverse = not self._sort_asc
        self._rows.sort(
            key=lambda r: (r[col] or 0) if col in ("size_bytes", "modified_at", "created_at")
            else str(r[col] or "").lower(),
            reverse=reverse,
        )
        self._render()

        # Update heading arrow
        for c, n, _ in self.COLUMNS:
            arrow = ""
            if c == col:
                arrow = "  ↑" if self._sort_asc else "  ↓"
            self.tree.heading(c, text=n + arrow)

    # ── Events ────────────────────────────────────────────────────────────

    def _on_select(self, _=None):
        row = self._get_selected_raw()
        if row:
            self.on_select(row)

    def _on_dbl(self, _=None):
        row = self._get_selected_raw()
        if row:
            self.on_double_click(row)

    def _get_selected_raw(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            idx = int(sel[0])
            return self._rows[idx]
        except (ValueError, IndexError):
            return None

    # ── Context menu ───────────────────────────────────────────────────────

    def _show_context_menu(self, event):
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
        self._ctx.post(event.x_root, event.y_root)

    def _ctx_open(self):
        row = self._get_selected_raw()
        if row:
            try:
                os.startfile(row["filepath"])
            except Exception as e:
                messagebox.showerror("Error", str(e))

    def _ctx_open_folder(self):
        row = self._get_selected_raw()
        if row:
            folder = os.path.dirname(row["filepath"])
            subprocess.Popen(f'explorer /select,"{row["filepath"]}"')

    def _ctx_copy_path(self):
        row = self._get_selected_raw()
        if row:
            self.clipboard_clear()
            self.clipboard_append(row["filepath"])

    def _ctx_favorite(self):
        row = self._get_selected_raw()
        if row:
            self.on_favorite(row)

    def _ctx_delete(self):
        row = self._get_selected_raw()
        if row:
            if messagebox.askyesno("Delete File",
                                   f"Permanently delete?\n{row['filepath']}",
                                   icon="warning"):
                try:
                    os.remove(row["filepath"])
                    self.on_delete(row)
                    # Remove from local list
                    try:
                        idx = self._rows.index(row)
                        self._rows.pop(idx)
                        self._render()
                    except ValueError:
                        pass
                except Exception as e:
                    messagebox.showerror("Delete Failed", str(e))
