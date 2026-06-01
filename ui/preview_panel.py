"""
Preview Panel v2 - Rich media preview: images, video info, code highlight, file details
USM Solutions Advanced Searcher
"""

import os
import json
import threading
import subprocess
import customtkinter as ctk
import tkinter as tk
from datetime import datetime
from pathlib import Path
from typing import Optional

from ui.theme import COLORS, FONTS, PREVIEW_WIDTH, TYPE_ICONS, TYPE_COLORS
from utils.thumbnails import get_image_thumbnail, get_video_thumbnail, PIL_AVAILABLE


def _fmt_size(b):
    if not b:
        return "0 B"
    for u in ["B", "KB", "MB", "GB", "TB"]:
        if b < 1024:
            return f"{b:.1f} {u}"
        b /= 1024
    return f"{b:.1f} PB"


def _fmt_ts(ts):
    if not ts:
        return "—"
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d  %H:%M")
    except Exception:
        return "—"


def _fmt_dur(s):
    if not s:
        return "—"
    s = int(s)
    h = s // 3600
    m = (s % 3600) // 60
    sec = s % 60
    if h:
        return f"{h}h {m}m {sec}s"
    return f"{m}m {sec}s" if m else f"{sec}s"


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
              ".tiff", ".tif", ".ico", ".heic", ".avif", ".psd"}
VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
              ".webm", ".m4v", ".3gp", ".mpeg", ".ts"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma", ".m4a"}
CODE_EXTS  = {".py", ".js", ".ts", ".jsx", ".tsx", ".html", ".css",
              ".json", ".xml", ".yaml", ".yml", ".cpp", ".c", ".h",
              ".cs", ".java", ".go", ".rs", ".php", ".rb", ".sh",
              ".bat", ".sql", ".md", ".txt"}

# Syntax highlight colours (simple keyword colouring)
CODE_COLORS = {
    "keyword":   "#C678DD",
    "string":    "#98C379",
    "comment":   "#5C6370",
    "number":    "#D19A66",
    "default":   "#ABB2BF",
}


class PreviewPanel(ctk.CTkFrame):
    """Right-side rich preview + info panel."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            width=PREVIEW_WIDTH,
            fg_color=COLORS["bg_sidebar"],
            corner_radius=0,
            **kwargs,
        )
        self.grid_propagate(False)
        self._current = None
        self._thumb_ref = None
        self._build()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=12, pady=(12, 4))
        ctk.CTkLabel(hdr, text="Preview", font=FONTS["heading"],
                     text_color=COLORS["text_primary"]).pack(side="left")
        ctk.CTkButton(
            hdr, text="⤢", width=28, height=28,
            fg_color="transparent", hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_muted"], font=("Segoe UI", 12),
            command=self._open_file,
        ).pack(side="right")

        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(fill="x", padx=10)

        # Thumbnail / icon area
        self._thumb_frame = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=10, height=170,
        )
        self._thumb_frame.pack(fill="x", padx=10, pady=10)
        self._thumb_frame.pack_propagate(False)

        self._thumb_lbl = ctk.CTkLabel(
            self._thumb_frame, text="", fg_color="transparent"
        )
        self._thumb_lbl.place(relx=0.5, rely=0.5, anchor="center")

        self._type_badge = ctk.CTkLabel(
            self._thumb_frame, text="", font=("Segoe UI Emoji", 38),
        )
        self._type_badge.place(relx=0.5, rely=0.5, anchor="center")

        # Resolution / duration overlay
        self._overlay = ctk.CTkLabel(
            self._thumb_frame, text="",
            font=("Segoe UI", 8, "bold"),
            fg_color=COLORS["bg_darkest"],
            text_color=COLORS["text_secondary"],
            corner_radius=4,
            width=80, height=18,
        )
        self._overlay.place(relx=0.02, rely=0.85)

        # File name
        self._name_lbl = ctk.CTkLabel(
            self, text="Select a file",
            font=("Segoe UI", 10, "bold"),
            text_color=COLORS["text_primary"],
            wraplength=PREVIEW_WIDTH - 24,
        )
        self._name_lbl.pack(padx=12, pady=(0, 6))

        # Tabbed info (Details / Preview / Tags)
        self._tab_var = tk.StringVar(value="Details")
        tab_bar = ctk.CTkSegmentedButton(
            self,
            values=["Details", "Preview", "Tags"],
            variable=self._tab_var,
            fg_color=COLORS["bg_card"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_card"],
            unselected_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=("Segoe UI", 9, "bold"),
            height=28,
            command=self._on_tab_change,
        )
        tab_bar.pack(fill="x", padx=10, pady=(0, 6))

        # Tab content frames
        self._details_frame = self._build_details_tab()
        self._preview_frame = self._build_preview_tab()
        self._tags_frame    = self._build_tags_tab()

        self._frames = {
            "Details": self._details_frame,
            "Preview": self._preview_frame,
            "Tags":    self._tags_frame,
        }
        self._show_tab("Details")

        # Action buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=(4, 6))
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=1)

        self._open_btn = ctk.CTkButton(
            btn_frame, text="📂 Open",
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=FONTS["small"], corner_radius=8, height=32,
            command=self._open_file, state="disabled",
        )
        self._open_btn.grid(row=0, column=0, padx=(0, 3), sticky="ew")

        self._folder_btn = ctk.CTkButton(
            btn_frame, text="📁 Folder",
            fg_color=COLORS["bg_hover"], hover_color=COLORS["bg_selected"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"], corner_radius=8, height=32,
            command=self._open_folder, state="disabled",
        )
        self._folder_btn.grid(row=0, column=1, padx=(3, 0), sticky="ew")

    def _build_details_tab(self):
        frame = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        fields = [
            ("Type",     "file_type"),
            ("Ext",      "extension"),
            ("Size",     "_size"),
            ("Modified", "_modified"),
            ("Created",  "_created"),
            ("Path",     "filepath"),
            ("Words",    "word_count"),
            ("Lines",    "line_count"),
            ("Pages",    "page_count"),
            ("Dims",     "_dims"),
            ("Duration", "_duration"),
        ]
        self._detail_vals = {}
        for label, key in fields:
            row = ctk.CTkFrame(frame, fg_color=COLORS["bg_card"], corner_radius=6)
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=label, font=("Segoe UI", 8, "bold"),
                         text_color=COLORS["text_muted"],
                         width=58, anchor="w").pack(side="left", padx=(8, 2), pady=5)
            val = ctk.CTkLabel(row, text="—", font=("Segoe UI", 9),
                               text_color=COLORS["text_secondary"],
                               anchor="w", wraplength=PREVIEW_WIDTH - 100)
            val.pack(side="left", padx=(0, 6), pady=5, fill="x", expand=True)
            self._detail_vals[key] = val
        return frame

    def _build_preview_tab(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")
        
        mode = 0 if ctk.get_appearance_mode() == "Light" else 1
        bg = COLORS["bg_card"][mode] if isinstance(COLORS["bg_card"], tuple) else COLORS["bg_card"]
        fg = CODE_COLORS["default"] # CODE_COLORS are not yet dynamic but we can keep them for now
        
        self._code_text = tk.Text(
            frame,
            bg=bg,
            fg=fg,
            font=("Consolas", 8),
            wrap="none",
            relief="flat",
            borderwidth=0,
            state="disabled",
            height=16,
        )
        self._code_text.pack(fill="both", expand=True, padx=6, pady=6)

        # Scrollbar
        vsb = tk.Scrollbar(frame, command=self._code_text.yview)
        self._code_text.configure(yscrollcommand=vsb.set)

        # Tag colours
        self._code_text.tag_configure("keyword", foreground=CODE_COLORS["keyword"])
        self._code_text.tag_configure("string",  foreground=CODE_COLORS["string"])
        self._code_text.tag_configure("comment", foreground=CODE_COLORS["comment"])
        self._code_text.tag_configure("number",  foreground=CODE_COLORS["number"])

        return frame

    def _build_tags_tab(self):
        frame = ctk.CTkFrame(self, fg_color="transparent")

        self._tags_scroll = ctk.CTkScrollableFrame(
            frame, fg_color="transparent", label_text=""
        )
        self._tags_scroll.pack(fill="both", expand=True)

        add_row = ctk.CTkFrame(frame, fg_color="transparent")
        add_row.pack(fill="x", padx=6, pady=4)
        self._tag_entry = ctk.CTkEntry(
            add_row, placeholder_text="Add tag…",
            fg_color=COLORS["bg_card"], border_color=COLORS["border"],
            text_color=COLORS["text_primary"], font=FONTS["small"],
            height=28,
        )
        self._tag_entry.pack(side="left", fill="x", expand=True, padx=(0, 4))
        ctk.CTkButton(
            add_row, text="+ Add", width=60, height=28,
            fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=FONTS["small"], corner_radius=6,
            command=self._add_tag,
        ).pack(side="right")
        return frame

    # ── Tab logic ─────────────────────────────────────────────────────────

    def _on_tab_change(self, tab):
        self._show_tab(tab)

    def _show_tab(self, tab):
        for name, frame in self._frames.items():
            frame.pack_forget()
        self._frames[tab].pack(fill="both", expand=True, padx=6)

    def refresh_theme(self):
        mode = 0 if ctk.get_appearance_mode() == "Light" else 1
        bg = COLORS["bg_card"][mode] if isinstance(COLORS["bg_card"], tuple) else COLORS["bg_card"]
        self._code_text.configure(bg=bg)
        # We could also make CODE_COLORS dynamic if needed

    # ── Public API ─────────────────────────────────────────────────────────

    def show_file(self, row, db=None):
        self._current = row
        self._db = db
        if not row:
            return

        fname = row["filename"] or "Unknown"
        self._name_lbl.configure(text=fname if len(fname) < 42 else fname[:39] + "…")

        ext   = (row["extension"] or "").lower()
        ftype = row["file_type"] or "Other"
        icon  = TYPE_ICONS.get(ftype, "📁")
        color = TYPE_COLORS.get(ftype, COLORS["text_muted"])
        self._type_badge.configure(text=icon, text_color=color)
        self._thumb_lbl.configure(image=None, text="")
        self._overlay.configure(text="")

        # Fill details
        d = self._detail_vals
        d["file_type"].configure(text=ftype)
        d["extension"].configure(text=row["extension"] or "—")
        d["_size"].configure(text=_fmt_size(row["size_bytes"]))
        d["_modified"].configure(text=_fmt_ts(row["modified_at"]))
        d["_created"].configure(text=_fmt_ts(row["created_at"]))
        d["filepath"].configure(text=row["filepath"] or "—")
        d["word_count"].configure(text=str(row["word_count"]) if row["word_count"] else "—")
        d["line_count"].configure(text=str(row["line_count"]) if row["line_count"] else "—")
        d["page_count"].configure(text=str(row["page_count"]) if row["page_count"] else "—")

        w = row["width_px"]
        h = row["height_px"]
        d["_dims"].configure(text=f"{w} × {h} px" if w and h else "—")
        d["_duration"].configure(text=_fmt_dur(row["duration_s"]) if row["duration_s"] else "—")

        # Overlay badge
        if w and h:
            self._overlay.configure(text=f" {w}×{h} ")
        elif row["duration_s"]:
            self._overlay.configure(text=f" {_fmt_dur(row['duration_s'])} ")

        # Buttons
        self._open_btn.configure(state="normal")
        self._folder_btn.configure(state="normal")

        # Load thumbnail
        self._type_badge.configure(text=icon)
        if PIL_AVAILABLE and ext in IMAGE_EXTS:
            threading.Thread(
                target=self._load_image, args=(row["filepath"],), daemon=True
            ).start()
        elif ext in VIDEO_EXTS:
            threading.Thread(
                target=self._load_video, args=(row["filepath"],), daemon=True
            ).start()

        # Preview tab: code
        if ext in CODE_EXTS:
            threading.Thread(
                target=self._load_code_preview, args=(row["filepath"], ext),
                daemon=True,
            ).start()
        else:
            self._clear_code_preview()

        # Tags tab
        self._refresh_tags()

    def clear(self):
        self._current = None
        self._name_lbl.configure(text="Select a file")
        self._thumb_lbl.configure(image=None, text="")
        self._type_badge.configure(text="")
        self._overlay.configure(text="")
        for v in self._detail_vals.values():
            v.configure(text="—")
        self._open_btn.configure(state="disabled")
        self._folder_btn.configure(state="disabled")

    # ── Thumbnail loading ─────────────────────────────────────────────────

    def _load_image(self, filepath):
        try:
            img = get_image_thumbnail(filepath, (PREVIEW_WIDTH - 24, 160))
            if img:
                self.after(0, self._update_thumbnail, img)
        except Exception:
            pass

    def _load_video(self, filepath):
        try:
            img = get_video_thumbnail(filepath, (PREVIEW_WIDTH - 24, 160))
            if img:
                self.after(0, self._update_thumbnail, img)
        except Exception:
            pass

    def _update_thumbnail(self, img):
        try:
            # Wrap PIL image in CTkImage for HighDPI support and to avoid warnings
            ctk_img = ctk.CTkImage(
                light_image=img, 
                dark_image=img, 
                size=(PREVIEW_WIDTH - 24, 160)
            )
            self._thumb_ref = ctk_img
            self._thumb_lbl.configure(image=ctk_img)
            self._type_badge.configure(text="")
        except Exception:
            pass

    # ── Code preview ──────────────────────────────────────────────────────

    def _load_code_preview(self, filepath, ext):
        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(3000)
            self.after(0, self._render_code, content, ext)
        except Exception:
            pass

    def _render_code(self, content: str, ext: str):
        import re
        self._code_text.configure(state="normal")
        self._code_text.delete("1.0", "end")
        self._code_text.insert("1.0", content)

        # Simple syntax highlighting by extension
        if ext in {".py"}:
            keywords = r'\b(def|class|import|from|return|if|else|elif|for|while|try|except|with|as|in|not|and|or|True|False|None|pass|break|continue|lambda|yield)\b'
            self._highlight(keywords, "keyword")
            self._highlight(r'#[^\n]*', "comment")
            self._highlight(r'("""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"[^"\\]*"|\'[^\'\\]*\')', "string")
        elif ext in {".js", ".ts", ".jsx", ".tsx"}:
            keywords = r'\b(const|let|var|function|return|if|else|for|while|class|import|export|from|async|await|new|this|true|false|null|undefined)\b'
            self._highlight(keywords, "keyword")
            self._highlight(r'//[^\n]*|/\*[\s\S]*?\*/', "comment")
            self._highlight(r'(".*?"|\'.*?\'|`.*?`)', "string")
        elif ext in {".html", ".htm"}:
            self._highlight(r'<[^>]+>', "keyword")
            self._highlight(r'(".*?")', "string")
            self._highlight(r'<!--.*?-->', "comment")
        elif ext in {".json"}:
            self._highlight(r'("[\w\-]+")\s*:', "keyword")
            self._highlight(r':\s*(".*?")', "string")
            self._highlight(r'\b(true|false|null)\b', "number")

        self._highlight(r'\b\d+\.?\d*\b', "number")
        self._code_text.configure(state="disabled")

    def _highlight(self, pattern: str, tag: str):
        import re
        content = self._code_text.get("1.0", "end")
        for m in re.finditer(pattern, content, re.MULTILINE | re.DOTALL):
            start_idx = f"1.0+{m.start()}c"
            end_idx   = f"1.0+{m.end()}c"
            self._code_text.tag_add(tag, start_idx, end_idx)

    def _clear_code_preview(self):
        self._code_text.configure(state="normal")
        self._code_text.delete("1.0", "end")
        self._code_text.configure(state="disabled")

    # ── Tags ─────────────────────────────────────────────────────────────

    def _refresh_tags(self):
        for w in self._tags_scroll.winfo_children():
            w.destroy()
        if not self._current or not hasattr(self, "_db") or not self._db:
            return
        try:
            tags = self._db.get_tags(self._current["filepath"])
        except Exception:
            tags = []
        if not tags:
            ctk.CTkLabel(self._tags_scroll, text="No tags yet.",
                         font=FONTS["small"], text_color=COLORS["text_muted"]).pack(pady=10)
            return
        flow = ctk.CTkFrame(self._tags_scroll, fg_color="transparent")
        flow.pack(fill="x")
        for tag in tags:
            badge = ctk.CTkFrame(flow, fg_color=COLORS["accent2"], corner_radius=12)
            badge.pack(side="left", padx=3, pady=3)
            ctk.CTkLabel(badge, text=f"  #{tag}  ", font=("Segoe UI", 9),
                         text_color="white").pack(side="left")
            ctk.CTkButton(badge, text="×", width=16, height=16,
                          fg_color="transparent", hover_color=COLORS["danger"],
                          text_color="white", font=("Segoe UI", 9),
                          command=lambda t=tag: self._remove_tag(t)).pack(side="right")

    def _add_tag(self):
        tag = self._tag_entry.get().strip().lower()
        if not tag or not self._current or not hasattr(self, "_db") or not self._db:
            return
        try:
            self._db.add_tag(self._current["filepath"], tag)
            self._tag_entry.delete(0, "end")
            self._refresh_tags()
        except Exception:
            pass

    def _remove_tag(self, tag):
        if not self._current or not hasattr(self, "_db") or not self._db:
            return
        try:
            self._db.remove_tag(self._current["filepath"], tag)
            self._refresh_tags()
        except Exception:
            pass

    # ── Actions ───────────────────────────────────────────────────────────

    def _open_file(self):
        if self._current:
            try:
                os.startfile(self._current["filepath"])
            except Exception:
                pass

    def _open_folder(self):
        if self._current:
            subprocess.Popen(f'explorer /select,"{self._current["filepath"]}"')
