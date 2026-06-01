"""
Duplicates Page - Find and manage duplicate files
USM Solutions Advanced Searcher
"""

import os
import threading
import customtkinter as ctk
from tkinter import messagebox
from ui.theme import COLORS, FONTS


def _fmt_size(b):
    if not b:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} TB"


class DuplicatesPage(ctk.CTkFrame):
    """Finds duplicate files by MD5 hash and lets user delete them."""

    def __init__(self, master, db, status_bar, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self.status_bar = status_bar
        self._groups = []
        self._build()

    def _build(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(hdr, text="💾  Duplicate File Finder", font=("Segoe UI", 20, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        self._scan_btn = ctk.CTkButton(
            hdr, text="🔍 Find Duplicates", height=36,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=FONTS["subhead"], corner_radius=8, command=self._find_duplicates)
        self._scan_btn.pack(side="right")

        # Info banner
        ctk.CTkLabel(
            self,
            text="ℹ️  Requires files to be indexed with hashing enabled (Settings → Compute Hashes).",
            font=("Segoe UI", 9), text_color=COLORS["text_muted"],
        ).pack(anchor="w", padx=24, pady=(0, 8))

        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=20)

        # Results area
        self._scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        self._scroll.pack(fill="both", expand=True, padx=16, pady=8)

        self._placeholder = ctk.CTkLabel(
            self._scroll,
            text="Click 'Find Duplicates' to scan the indexed database for duplicate files.",
            font=FONTS["body"], text_color=COLORS["text_muted"],
        )
        self._placeholder.pack(pady=60)

    def _find_duplicates(self):
        self._scan_btn.configure(state="disabled", text="Scanning…")
        self.status_bar.set_status("Searching for duplicates…")
        self.status_bar.show_progress()
        threading.Thread(target=self._do_find, daemon=True).start()

    def _do_find(self):
        groups = self.db.find_duplicates()
        self.after(0, self._show_results, groups)

    def _show_results(self, groups):
        self.status_bar.hide_progress()
        self._scan_btn.configure(state="normal", text="🔍 Find Duplicates")
        self._groups = groups

        for w in self._scroll.winfo_children():
            w.destroy()

        if not groups:
            ctk.CTkLabel(self._scroll, text="✅  No duplicate files found.",
                         font=FONTS["body"], text_color=COLORS["success"]).pack(pady=60)
            self.status_bar.set_status("No duplicates found.", COLORS["success"])
            return

        total_wasted = 0
        self.status_bar.set_status(f"Found {len(groups)} duplicate groups.", COLORS["warning"])

        for grp in groups:
            paths = grp["paths"]
            try:
                size = os.path.getsize(paths[0])
            except Exception:
                size = 0
            wasted = size * (len(paths) - 1)
            total_wasted += wasted

            card = ctk.CTkFrame(self._scroll, fg_color=COLORS["bg_card"], corner_radius=10)
            card.pack(fill="x", pady=6)

            # Card header
            ch = ctk.CTkFrame(card, fg_color=COLORS["bg_hover"], corner_radius=8)
            ch.pack(fill="x", padx=8, pady=(8, 4))
            ctk.CTkLabel(
                ch,
                text=f"🔁  {len(paths)} copies  •  {_fmt_size(size)} each  •  wastes {_fmt_size(wasted)}",
                font=FONTS["small"], text_color=COLORS["warning"],
            ).pack(side="left", padx=12, pady=6)
            ctk.CTkLabel(
                ch, text=f"MD5: {grp['hash'][:16]}…",
                font=("Consolas", 8), text_color=COLORS["text_muted"],
            ).pack(side="right", padx=12, pady=6)

            # Each path
            for i, path in enumerate(paths):
                prow = ctk.CTkFrame(card, fg_color="transparent")
                prow.pack(fill="x", padx=12, pady=2)
                ctk.CTkLabel(
                    prow,
                    text=f"{'[ORIGINAL]' if i==0 else f'[COPY {i}]':11s}  {path}",
                    font=("Consolas", 9),
                    text_color=COLORS["accent3"] if i == 0 else COLORS["text_secondary"],
                    anchor="w",
                ).pack(side="left", fill="x", expand=True)
                if i > 0:
                    ctk.CTkButton(
                        prow, text="🗑️", width=32, height=26,
                        fg_color=COLORS["danger"], hover_color="#C53030",
                        font=("Segoe UI", 10), corner_radius=6,
                        command=lambda p=path, c=card: self._delete_copy(p, c),
                    ).pack(side="right", padx=4)

        ctk.CTkLabel(
            self._scroll,
            text=f"Total wasted space: {_fmt_size(total_wasted)}",
            font=FONTS["subhead"], text_color=COLORS["danger"],
        ).pack(pady=12)

    def _delete_copy(self, path, card):
        if messagebox.askyesno("Delete Duplicate", f"Delete this copy?\n{path}", icon="warning"):
            try:
                os.remove(path)
                self.db.delete_file(path)
                self.status_bar.set_status(f"Deleted: {path}", COLORS["success"])
                # Refresh
                self._find_duplicates()
            except Exception as e:
                messagebox.showerror("Error", str(e))
