"""
Favorites & History Pages
USM Solutions Advanced Searcher
"""

import os
import subprocess
import customtkinter as ctk
from tkinter import messagebox
from ui.theme import COLORS, FONTS


class FavoritesPage(ctk.CTkFrame):
    """Displays bookmarked files."""

    def __init__(self, master, db, status_bar, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self.status_bar = status_bar
        self._build()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(hdr, text="⭐  Favorites", font=("Segoe UI", 20, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        ctk.CTkButton(hdr, text="⟳ Refresh", width=80, height=32,
                      fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
                      text_color=COLORS["text_secondary"], font=FONTS["small"],
                      corner_radius=8, command=self.refresh).pack(side="right")

        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=20)

        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        self._scroll.pack(fill="both", expand=True, padx=16, pady=8)

        self.refresh()

    def refresh(self):
        for w in self._scroll.winfo_children():
            w.destroy()
        favs = self.db.get_favorites()
        if not favs:
            ctk.CTkLabel(self._scroll, text="No favorites yet. Right-click a file → Add to Favorites.",
                         font=FONTS["body"], text_color=COLORS["text_muted"]).pack(pady=60)
            return
        for path in favs:
            exists = os.path.exists(path)
            row = ctk.CTkFrame(self._scroll, fg_color=COLORS["bg_card"], corner_radius=8)
            row.pack(fill="x", pady=4)

            icon = "📄" if exists else "⚠️"
            color = COLORS["text_secondary"] if exists else COLORS["warning"]
            ctk.CTkLabel(row, text=f"{icon}  {path}", font=FONTS["small"],
                         text_color=color, anchor="w").pack(side="left", padx=12, pady=10, fill="x", expand=True)

            ctk.CTkButton(row, text="📂", width=32, height=28,
                          fg_color="transparent", hover_color=COLORS["bg_hover"],
                          text_color=COLORS["accent"], font=("Segoe UI Emoji", 12),
                          command=lambda p=path: subprocess.Popen(f'explorer /select,"{p}"')).pack(side="right", padx=2, pady=4)
            ctk.CTkButton(row, text="✕", width=28, height=28,
                          fg_color="transparent", hover_color=COLORS["danger"],
                          text_color=COLORS["text_muted"], font=("Segoe UI", 10, "bold"),
                          command=lambda p=path: self._remove(p)).pack(side="right", padx=(0, 8), pady=4)

    def _remove(self, path):
        self.db.remove_favorite(path)
        self.status_bar.set_status(f"Removed from favorites: {os.path.basename(path)}")
        self.refresh()


class HistoryPage(ctk.CTkFrame):
    """Shows recent search queries."""

    def __init__(self, master, db, on_search=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self.on_search = on_search or (lambda q: None)
        self._build()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(hdr, text="🕐  Search History", font=("Segoe UI", 20, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        ctk.CTkButton(hdr, text="⟳ Refresh", width=80, height=32,
                      fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
                      text_color=COLORS["text_secondary"], font=FONTS["small"],
                      corner_radius=8, command=self.refresh).pack(side="right")

        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=20)

        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        self._scroll.pack(fill="both", expand=True, padx=16, pady=8)

        self.refresh()

    def refresh(self):
        for w in self._scroll.winfo_children():
            w.destroy()
        history = self.db.get_search_history()
        if not history:
            ctk.CTkLabel(self._scroll, text="No search history yet.",
                         font=FONTS["body"], text_color=COLORS["text_muted"]).pack(pady=60)
            return
        for query in history:
            row = ctk.CTkFrame(self._scroll, fg_color=COLORS["bg_card"], corner_radius=8)
            row.pack(fill="x", pady=3)
            ctk.CTkLabel(row, text=f"🕐  {query}", font=FONTS["body"],
                         text_color=COLORS["text_secondary"], anchor="w").pack(
                             side="left", padx=12, pady=8, fill="x", expand=True)
            ctk.CTkButton(row, text="Search Again", width=100, height=28,
                          fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                          font=FONTS["small"], corner_radius=6,
                          command=lambda q=query: self.on_search(q)).pack(side="right", padx=8, pady=6)
