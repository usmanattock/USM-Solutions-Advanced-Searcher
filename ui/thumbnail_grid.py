"""
Thumbnail Grid View - Lazy-loading responsive grid with hover effects
USM Solutions Advanced Searcher
"""

import os
import threading
import tkinter as tk
import customtkinter as ctk
from typing import List, Callable, Optional

from ui.theme import COLORS, FONTS, TYPE_ICONS, TYPE_COLORS
from utils.thumbnails import get_image_thumbnail, get_video_thumbnail, PIL_AVAILABLE


def _fmt_size(b):
    if not b:
        return ""
    for unit in ["B", "KB", "MB", "GB"]:
        if b < 1024:
            return f"{b:.0f}{unit}"
        b /= 1024
    return f"{b:.1f}TB"


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
              ".tiff", ".ico", ".heic", ".avif", ".psd"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
              ".webm", ".m4v", ".3gp", ".mpeg", ".ts"}

CARD_W     = 170
CARD_H     = 195
THUMB_SIZE = (150, 110)
COLS       = 5    # will adapt to width


class ThumbnailCard(ctk.CTkFrame):
    """Single file card in the grid view."""

    def __init__(self, master, row_data: dict,
                 on_select: Callable = None,
                 on_dbl: Callable = None,
                 **kwargs):
        super().__init__(
            master,
            width=CARD_W, height=CARD_H,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
            cursor="hand2",
            **kwargs,
        )
        self.row_data  = row_data
        self.on_select = on_select or (lambda r: None)
        self.on_dbl    = on_dbl    or (lambda r: None)
        self._selected = False
        self._thumb_ref = None
        self.pack_propagate(False)
        self._build()
        self._bind_all()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        ext       = (self.row_data.get("extension") or "").lower()
        ftype     = self.row_data.get("file_type") or "Other"
        icon      = TYPE_ICONS.get(ftype, "📁")
        icon_clr  = TYPE_COLORS.get(ftype, COLORS["text_muted"])

        # Thumbnail area
        self._thumb_frame = ctk.CTkFrame(
            self, width=CARD_W - 10, height=THUMB_SIZE[1] + 4,
            fg_color=COLORS["bg_darkest"], corner_radius=8,
        )
        self._thumb_frame.pack(padx=5, pady=(6, 0))
        self._thumb_frame.pack_propagate(False)

        self._icon_lbl = ctk.CTkLabel(
            self._thumb_frame,
            text=icon, font=("Segoe UI Emoji", 32),
            text_color=icon_clr,
        )
        self._icon_lbl.place(relx=0.5, rely=0.5, anchor="center")

        self._thumb_lbl = ctk.CTkLabel(
            self._thumb_frame, text="", fg_color="transparent",
        )
        self._thumb_lbl.place(relx=0.5, rely=0.5, anchor="center")

        # Type badge
        badge = ctk.CTkLabel(
            self._thumb_frame,
            text=ext.upper() or ftype[:4],
            font=("Segoe UI", 7, "bold"),
            fg_color=icon_clr,
            text_color="white",
            corner_radius=4,
            width=36, height=14,
        )
        badge.place(relx=1.0, rely=0.0, anchor="ne", x=-4, y=4)

        # File name
        fname = self.row_data.get("filename") or ""
        if len(fname) > 22:
            fname = fname[:19] + "…"
        self._name_lbl = ctk.CTkLabel(
            self, text=fname,
            font=("Segoe UI", 9, "bold"),
            text_color=COLORS["text_primary"],
            wraplength=CARD_W - 12,
        )
        self._name_lbl.pack(pady=(4, 0))

        # Meta info
        meta = self._build_meta()
        self._meta_lbl = ctk.CTkLabel(
            self, text=meta,
            font=("Segoe UI", 8),
            text_color=COLORS["text_muted"],
        )
        self._meta_lbl.pack()

        # Load thumbnail in background
        if PIL_AVAILABLE and ext in IMAGE_EXTS:
            threading.Thread(
                target=self._load_thumb,
                args=(self.row_data.get("filepath"), "image"),
                daemon=True,
            ).start()
        elif ext in VIDEO_EXTS:
            threading.Thread(
                target=self._load_thumb,
                args=(self.row_data.get("filepath"), "video"),
                daemon=True,
            ).start()

    def _build_meta(self) -> str:
        parts = []
        size = self.row_data.get("size_bytes")
        if size:
            parts.append(_fmt_size(size))
        w = self.row_data.get("width_px")
        h = self.row_data.get("height_px")
        if w and h:
            parts.append(f"{w}×{h}")
        dur = self.row_data.get("duration_s")
        if dur:
            mins = int(dur) // 60
            secs = int(dur) % 60
            parts.append(f"{mins}:{secs:02d}")
        return "  ".join(parts)

    def _load_thumb(self, filepath, kind):
        if not filepath or not os.path.exists(filepath):
            return
        img = None
        try:
            if kind == "image":
                img = get_image_thumbnail(filepath, THUMB_SIZE)
            elif kind == "video":
                img = get_video_thumbnail(filepath, THUMB_SIZE)
        except Exception:
            return

        if img:
            # Wrap PIL image in CTkImage and update UI in main thread
            self.after(0, self._update_thumbnail, img)

    def _update_thumbnail(self, img):
        try:
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=THUMB_SIZE)
            self._thumb_ref = ctk_img
            self._thumb_lbl.configure(image=ctk_img)
            self._icon_lbl.configure(text="")
        except Exception:
            pass

    # ── Events ────────────────────────────────────────────────────────────

    def _bind_all(self):
        widgets = [self, self._thumb_frame, self._name_lbl, self._meta_lbl]
        for w in widgets:
            w.bind("<Button-1>",   lambda e: self._on_click())
            w.bind("<Double-1>",   lambda e: self.on_dbl(self.row_data))
            w.bind("<Enter>",      lambda e: self._hover(True))
            w.bind("<Leave>",      lambda e: self._hover(False))
            w.bind("<Button-3>",   lambda e: self._right_click(e))

    def _on_click(self):
        self.on_select(self.row_data)

    def _hover(self, entering: bool):
        if self._selected:
            return
        self.configure(
            fg_color=COLORS["bg_hover"] if entering else COLORS["bg_card"],
            border_color=COLORS["accent"] if entering else COLORS["border"],
        )

    def set_selected(self, selected: bool):
        self._selected = selected
        self.configure(
            fg_color=COLORS["bg_selected"] if selected else COLORS["bg_card"],
            border_color=COLORS["accent"] if selected else COLORS["border"],
        )

    def _right_click(self, event):
        # Reuse same context menu logic via callback
        self.on_select(self.row_data)


class ThumbnailGrid(ctk.CTkFrame):
    """Scrollable grid view with lazy-loading cards."""

    def __init__(self, master,
                 on_select: Callable = None,
                 on_double_click: Callable = None,
                 **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.on_select = on_select or (lambda r: None)
        self.on_double_click = on_double_click or (lambda r: None)

        self._rows: List[dict] = []
        self._cards: List[ThumbnailCard] = []
        self._selected_card: Optional[ThumbnailCard] = None
        self._card_w = CARD_W

        self._build()
        self.bind("<Configure>", self._on_resize)

    def _build(self):
        self._scroll = ctk.CTkScrollableFrame(
            self, fg_color="transparent", label_text=""
        )
        self._scroll.pack(fill="both", expand=True)
        self._inner = self._scroll

    def load_rows(self, rows):
        # Convert sqlite3.Row or any row-like to plain dicts
        self._rows = [
            dict(r) if hasattr(r, "keys") else r
            for r in rows
        ]
        self.after(10, self._render)   # defer so widget has valid width

    def clear(self):
        self._rows.clear()
        self._clear_cards()

    def _clear_cards(self):
        for card in self._cards:
            card.destroy()
        self._cards.clear()
        self._selected_card = None

    def _render(self):
        if not self._rows:
            self._clear_cards()
            return

        self.update_idletasks()
        
        # Calculate columns based on available width
        w = self.winfo_width()
        if w <= 1:
            w = self.master.winfo_width()
        
        # Still no width? Defer and try again
        if w <= 1:
            self.after(50, self._render)
            return

        self._clear_cards()
        cols = max(1, (w - 30) // (CARD_W + 12))

        for i, row in enumerate(self._rows):
            col = i % cols
            r   = i // cols

            card = ThumbnailCard(
                self._inner,
                row_data=row,
                on_select=self._on_card_select,
                on_dbl=self.on_double_click,
            )
            card.grid(row=r, column=col, padx=6, pady=6, sticky="n")
            self._cards.append(card)

    def _on_card_select(self, row_data):
        # Deselect previous
        if self._selected_card:
            self._selected_card.set_selected(False)
        # Select new
        for card in self._cards:
            if card.row_data is row_data or card.row_data == row_data:
                card.set_selected(True)
                self._selected_card = card
                break
        self.on_select(row_data)

    def _on_resize(self, event=None):
        if self._rows:
            self.after(150, self._render)
