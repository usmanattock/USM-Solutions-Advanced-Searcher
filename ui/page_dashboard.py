"""
Dashboard Page - Stats, file-type breakdown, drive overview, recent scans
USM Solutions Advanced Searcher
"""

import os
import ctypes
import customtkinter as ctk
from datetime import datetime
from ui.theme import COLORS, FONTS, TYPE_ICONS, TYPE_COLORS


def _fmt_size(b):
    if not b:
        return "0 B"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if b < 1024:
            return f"{b:.1f} {unit}"
        b /= 1024
    return f"{b:.1f} PB"


class StatCard(ctk.CTkFrame):
    def __init__(self, master, icon, label, value, color=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_card"], corner_radius=12, **kwargs)
        color = color or COLORS["accent"]
        ctk.CTkLabel(self, text=icon, font=("Segoe UI Emoji", 22), text_color=color).pack(pady=(14, 2))
        ctk.CTkLabel(self, text=value, font=("Segoe UI", 18, "bold"), text_color=COLORS["text_primary"]).pack()
        ctk.CTkLabel(self, text=label, font=("Segoe UI", 9), text_color=COLORS["text_muted"]).pack(pady=(0, 12))


class DashboardPage(ctk.CTkFrame):
    def __init__(self, master, db, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self._build()

    def _build(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        scroll.pack(fill="both", expand=True)

        hdr = ctk.CTkFrame(scroll, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 8))
        ctk.CTkLabel(hdr, text="📊  Dashboard", font=("Segoe UI", 20, "bold"),
                     text_color=COLORS["text_primary"]).pack(side="left")
        ctk.CTkButton(hdr, text="⟳ Refresh", width=90, height=32,
                      fg_color=COLORS["bg_card"], hover_color=COLORS["bg_hover"],
                      text_color=COLORS["text_secondary"], font=FONTS["small"],
                      corner_radius=8, command=self.refresh).pack(side="right")

        self._cards_frame = ctk.CTkFrame(scroll, fg_color="transparent")
        self._cards_frame.pack(fill="x", padx=24, pady=8)

        ctk.CTkLabel(scroll, text="File Type Breakdown", font=FONTS["heading"],
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=24, pady=(16, 4))
        self._breakdown_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        self._breakdown_frame.pack(fill="x", padx=24, pady=4)

        ctk.CTkLabel(scroll, text="Drive Overview", font=FONTS["heading"],
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=24, pady=(16, 4))
        self._drives_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        self._drives_frame.pack(fill="x", padx=24, pady=4)

        ctk.CTkLabel(scroll, text="Recent Scans", font=FONTS["heading"],
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=24, pady=(16, 4))
        self._scans_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        self._scans_frame.pack(fill="x", padx=24, pady=(4, 20))

        self.refresh()

    def refresh(self):
        stats = self.db.get_stats()
        self._refresh_cards(stats)
        self._refresh_breakdown(stats)
        self._refresh_drives()
        self._refresh_scans()

    def _refresh_cards(self, stats):
        for w in self._cards_frame.winfo_children():
            w.destroy()
        for i in range(4):
            self._cards_frame.columnconfigure(i, weight=1)
        total = stats.get("total_files", 0)
        by_type = stats.get("by_type", {})
        cards = [
            ("📁", "Total Files",  f"{total:,}",                    COLORS["accent"]),
            ("💾", "Total Size",   _fmt_size(stats.get("total_size", 0)), COLORS["accent2"]),
            ("🖼️", "Images",       f"{by_type.get('Image', 0):,}",  COLORS["accent3"]),
            ("🎬", "Videos",       f"{by_type.get('Video', 0):,}",  COLORS["accent4"]),
        ]
        for col, (icon, lbl, val, color) in enumerate(cards):
            StatCard(self._cards_frame, icon, lbl, val, color).grid(
                row=0, column=col, padx=8, pady=4, sticky="nsew")

    def _refresh_breakdown(self, stats):
        for w in self._breakdown_frame.winfo_children():
            w.destroy()
        by_type = stats.get("by_type", {})
        total = stats.get("total_files", 1) or 1
        for ftype, count in sorted(by_type.items(), key=lambda x: -x[1]):
            pct = count / total
            row = ctk.CTkFrame(self._breakdown_frame, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=6)
            icon = TYPE_ICONS.get(ftype, "📁")
            color = TYPE_COLORS.get(ftype, COLORS["text_muted"])
            ctk.CTkLabel(row, text=f"{icon} {ftype}", font=FONTS["small"],
                         text_color=COLORS["text_secondary"], width=110, anchor="w").pack(side="left")
            bar_bg = ctk.CTkFrame(row, fg_color=COLORS["bg_hover"], corner_radius=4, height=8)
            bar_bg.pack(side="left", fill="x", expand=True, padx=(8, 12))
            bar_bg.pack_propagate(False)
            ctk.CTkFrame(bar_bg, fg_color=color, corner_radius=4, height=8,
                         width=int(max(pct * 300, 2))).pack(side="left", fill="y")
            ctk.CTkLabel(row, text=f"{count:,}  ({pct*100:.1f}%)", font=FONTS["small"],
                         text_color=COLORS["text_muted"], width=110, anchor="e").pack(side="right")

    def _refresh_drives(self):
        for w in self._drives_frame.winfo_children():
            w.destroy()
        drives = []
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            path = f"{letter}:\\"
            if os.path.exists(path):
                try:
                    free_bytes  = ctypes.c_ulonglong(0)
                    total_bytes = ctypes.c_ulonglong(0)
                    ctypes.windll.kernel32.GetDiskFreeSpaceExW(
                        path, None, ctypes.byref(total_bytes), ctypes.byref(free_bytes))
                    drives.append((path, total_bytes.value, free_bytes.value))
                except Exception:
                    drives.append((path, 0, 0))
        if not drives:
            ctk.CTkLabel(self._drives_frame, text="No drives detected.",
                         text_color=COLORS["text_muted"]).pack(pady=16)
            return
        for path, total_b, free_b in drives:
            used_b = total_b - free_b
            pct = (used_b / total_b) if total_b else 0
            row = ctk.CTkFrame(self._drives_frame, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=8)
            ctk.CTkLabel(row, text=f"💿 {path}", font=FONTS["subhead"],
                         text_color=COLORS["text_primary"], width=80, anchor="w").pack(side="left")
            bar_bg = ctk.CTkFrame(row, fg_color=COLORS["bg_hover"], corner_radius=5, height=10)
            bar_bg.pack(side="left", fill="x", expand=True, padx=8)
            bar_bg.pack_propagate(False)
            color = (COLORS["danger"] if pct > 0.9 else
                     COLORS["warning"] if pct > 0.7 else COLORS["accent3"])
            ctk.CTkFrame(bar_bg, fg_color=color, corner_radius=5, height=10,
                         width=int(max(pct * 250, 2))).pack(side="left", fill="y")
            ctk.CTkLabel(
                row,
                text=f"{_fmt_size(used_b)} / {_fmt_size(total_b)}  ({pct*100:.0f}%)",
                font=FONTS["small"], text_color=COLORS["text_muted"], width=180, anchor="e",
            ).pack(side="right")

    def _refresh_scans(self):
        for w in self._scans_frame.winfo_children():
            w.destroy()
        scans = self.db.get_scan_history()
        if not scans:
            ctk.CTkLabel(self._scans_frame, text="No scans yet.",
                         text_color=COLORS["text_muted"], font=FONTS["small"]).pack(pady=16)
            return
        for scan in scans[:8]:
            row = ctk.CTkFrame(self._scans_frame, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=5)
            try:
                ts = datetime.fromtimestamp(scan["scanned_at"]).strftime("%Y-%m-%d %H:%M")
            except Exception:
                ts = "—"
            ctk.CTkLabel(row, text=f"📁 {scan['path']}", font=FONTS["small"],
                         text_color=COLORS["text_secondary"], anchor="w").pack(side="left")
            ctk.CTkLabel(
                row,
                text=f"{scan['file_count']:,} files  •  {scan['duration_s']:.1f}s  •  {ts}",
                font=FONTS["small"], text_color=COLORS["text_muted"], anchor="e",
            ).pack(side="right")
