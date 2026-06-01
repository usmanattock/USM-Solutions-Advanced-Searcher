"""
Splash Screen - Animated startup screen
USM Solutions Advanced Searcher
"""

import tkinter as tk
import customtkinter as ctk
import threading
import time
from ui.theme import COLORS, APP_NAME, VERSION


class SplashScreen(tk.Toplevel):
    """Animated splash screen shown on startup."""

    def __init__(self, master, on_done: callable = None):
        super().__init__(master)
        self.on_done = on_done or (lambda: None)
        self._progress = 0

        # Window setup
        self.overrideredirect(True)
        self.configure(bg=COLORS["bg_darkest"])
        self.attributes("-topmost", True)
        self.attributes("-alpha", 0.0)

        W, H = 520, 320
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - W) // 2
        y = (sh - H) // 2
        self.geometry(f"{W}x{H}+{x}+{y}")

        self._build(W, H)
        self._fade_in()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self, W, H):
        canvas = tk.Canvas(self, width=W, height=H,
                           bg=COLORS["bg_darkest"], highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        # Gradient-like background strips
        for i in range(H):
            ratio = i / H
            r1, g1, b1 = 0x0A, 0x0D, 0x14
            r2, g2, b2 = 0x0F, 0x13, 0x20
            r = int(r1 + (r2 - r1) * ratio)
            g = int(g1 + (g2 - g1) * ratio)
            b = int(b1 + (b2 - b1) * ratio)
            color = f"#{r:02x}{g:02x}{b:02x}"
            canvas.create_line(0, i, W, i, fill=color)

        # Glow circle
        for r in range(90, 0, -10):
            alpha = int(255 * (1 - r / 90) * 0.15)
            canvas.create_oval(
                W//2 - r, 80 - r, W//2 + r, 80 + r,
                fill="", outline=COLORS["accent"], width=1,
            )

        # Icon
        canvas.create_text(W//2, 90, text="⚡", font=("Segoe UI Emoji", 46),
                            fill=COLORS["accent"])

        # Title
        canvas.create_text(W//2, 160, text="USM Solutions", font=("Segoe UI", 22, "bold"),
                            fill=COLORS["text_primary"])
        canvas.create_text(W//2, 190, text="Advanced Searcher",
                            font=("Segoe UI", 13), fill=COLORS["text_secondary"])
        canvas.create_text(W//2, 215, text=f"Version {VERSION}",
                            font=("Segoe UI", 9), fill=COLORS["text_muted"])

        # Progress bar background
        bar_x1, bar_y1 = 80, 258
        bar_x2, bar_y2 = W - 80, 270
        canvas.create_rectangle(bar_x1, bar_y1, bar_x2, bar_y2,
                                 fill=COLORS["bg_hover"], outline="", width=0)

        # Progress bar fill (animated)
        self._bar_fill = canvas.create_rectangle(
            bar_x1, bar_y1, bar_x1, bar_y2,
            fill=COLORS["accent"], outline="", width=0,
        )
        self._status_text = canvas.create_text(
            W//2, 288, text="Initializing…",
            font=("Segoe UI", 9), fill=COLORS["text_muted"],
        )
        self._canvas = canvas
        self._bar_x1 = bar_x1
        self._bar_x2 = bar_x2
        self._bar_y1 = bar_y1
        self._bar_y2 = bar_y2

    # ── Animation ──────────────────────────────────────────────────────────

    def _fade_in(self):
        alpha = self.attributes("-alpha")
        if alpha < 1.0:
            self.attributes("-alpha", min(alpha + 0.08, 1.0))
            self.after(20, self._fade_in)
        else:
            self._animate_progress()

    def _animate_progress(self):
        steps = [
            (20,  "Loading database…"),
            (45,  "Initialising search engine…"),
            (70,  "Building UI components…"),
            (90,  "Applying theme…"),
            (100, "Ready!"),
        ]
        self._run_steps(steps, 0)

    def _run_steps(self, steps, idx):
        if idx >= len(steps):
            self.after(400, self._fade_out)
            return
        pct, msg = steps[idx]
        self._update_progress(pct, msg)
        self.after(350, self._run_steps, steps, idx + 1)

    def _update_progress(self, pct: int, msg: str):
        bar_w = self._bar_x2 - self._bar_x1
        fill_x = self._bar_x1 + int(bar_w * pct / 100)
        self._canvas.coords(
            self._bar_fill,
            self._bar_x1, self._bar_y1, fill_x, self._bar_y2,
        )
        self._canvas.itemconfig(self._status_text, text=msg)

    def _fade_out(self):
        alpha = self.attributes("-alpha")
        if alpha > 0.0:
            self.attributes("-alpha", max(alpha - 0.1, 0.0))
            self.after(20, self._fade_out)
        else:
            self.destroy()
            self.on_done()
