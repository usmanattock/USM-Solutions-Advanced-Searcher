"""
Status Bar - Progress, file count, and scan status
USM Solutions Advanced Searcher
"""

import customtkinter as ctk
from ui.theme import COLORS, FONTS, STATUS_BAR_H


class StatusBar(ctk.CTkFrame):
    """Bottom status bar with progress indicator."""

    def __init__(self, master, **kwargs):
        super().__init__(
            master,
            height=STATUS_BAR_H,
            fg_color=COLORS["bg_darkest"],
            corner_radius=0,
            **kwargs,
        )
        self.pack_propagate(False)
        self._build()

    def _build(self):
        # Left status text
        self._status_label = ctk.CTkLabel(
            self,
            text="Ready  •  Start a scan to index files",
            font=("Segoe UI", 9),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self._status_label.pack(side="left", padx=12, fill="y")

        # Progress bar (hidden by default)
        self._progress = ctk.CTkProgressBar(
            self,
            width=180,
            height=6,
            fg_color=COLORS["bg_hover"],
            progress_color=COLORS["accent"],
            corner_radius=3,
        )
        self._progress.set(0)

        # Right: file count
        self._count_label = ctk.CTkLabel(
            self,
            text="",
            font=("Segoe UI", 9),
            text_color=COLORS["text_muted"],
            anchor="e",
        )
        self._count_label.pack(side="right", padx=12, fill="y")

        # Watcher indicator
        self._watcher_dot = ctk.CTkLabel(
            self,
            text="● Watcher Off",
            font=("Segoe UI", 9),
            text_color=COLORS["text_muted"],
        )
        self._watcher_dot.pack(side="right", padx=8, fill="y")

    # ── Public API ─────────────────────────────────────────────────────────

    def set_status(self, text: str, color: str = None):
        self._status_label.configure(
            text=text,
            text_color=color or COLORS["text_muted"],
        )

    def set_count(self, results: int, total: int):
        if total:
            self._count_label.configure(
                text=f"{results:,} results  |  {total:,} indexed"
            )
        else:
            self._count_label.configure(text=f"{results:,} results")

    def show_progress(self, value: float = None):
        """value in 0..1, or None for indeterminate."""
        self._progress.pack(side="right", padx=8, fill="y")
        if value is None:
            self._progress.configure(mode="indeterminate")
            self._progress.start()
        else:
            self._progress.configure(mode="determinate")
            self._progress.stop()
            self._progress.set(value)

    def hide_progress(self):
        self._progress.stop()
        self._progress.pack_forget()

    def set_watcher(self, active: bool):
        if active:
            self._watcher_dot.configure(
                text="● Watcher On", text_color=COLORS["success"]
            )
        else:
            self._watcher_dot.configure(
                text="● Watcher Off", text_color=COLORS["text_muted"]
            )
