"""
Sidebar Navigation Panel
USM Solutions Advanced Searcher
"""

import customtkinter as ctk
from ui.theme import COLORS, FONTS, SIDEBAR_WIDTH, TYPE_ICONS, APP_NAME, VERSION


class Sidebar(ctk.CTkFrame):
    """Left navigation sidebar with animated hover effects."""

    NAV_ITEMS = [
        ("🔍", "Search",      "search"),
        ("📊", "Dashboard",   "dashboard"),
        ("💾", "Duplicates",  "duplicates"),
        ("⭐", "Favorites",   "favorites"),
        ("🕐", "History",     "history"),
        ("⚙️", "Settings",    "settings"),
    ]

    def __init__(self, master, on_navigate, **kwargs):
        super().__init__(
            master,
            width=SIDEBAR_WIDTH,
            fg_color=COLORS["bg_sidebar"],
            corner_radius=0,
            **kwargs,
        )
        self.on_navigate = on_navigate
        self._active = "search"
        self._buttons = {}
        self._build()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_propagate(False)
        self.configure(width=SIDEBAR_WIDTH)

        # ── Logo area ──
        logo_frame = ctk.CTkFrame(self, fg_color="transparent")
        logo_frame.pack(fill="x", pady=(20, 10), padx=15)

        ctk.CTkLabel(
            logo_frame,
            text="⚡",
            font=("Segoe UI Emoji", 28),
            text_color=COLORS["accent"],
        ).pack(side="left")

        title_frame = ctk.CTkFrame(logo_frame, fg_color="transparent")
        title_frame.pack(side="left", padx=(8, 0))

        ctk.CTkLabel(
            title_frame,
            text="USM",
            font=("Segoe UI", 16, "bold"),
            text_color=COLORS["text_primary"],
        ).pack(anchor="w")

        ctk.CTkLabel(
            title_frame,
            text="Advanced Searcher",
            font=("Segoe UI", 8),
            text_color=COLORS["text_secondary"],
        ).pack(anchor="w")

        # Divider
        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(
            fill="x", padx=15, pady=(10, 15)
        )

        # ── Nav items ──
        nav_frame = ctk.CTkFrame(self, fg_color="transparent")
        nav_frame.pack(fill="x", padx=8)

        for icon, label, key in self.NAV_ITEMS:
            btn = self._make_nav_button(nav_frame, icon, label, key)
            btn.pack(fill="x", pady=2)
            self._buttons[key] = btn

        # ── File type quick filters ──
        ctk.CTkFrame(self, height=1, fg_color=COLORS["border"]).pack(
            fill="x", padx=15, pady=(15, 10)
        )

        ctk.CTkLabel(
            self,
            text="QUICK FILTER",
            font=("Segoe UI", 8, "bold"),
            text_color=COLORS["text_muted"],
        ).pack(anchor="w", padx=20, pady=(0, 8))

        filter_frame = ctk.CTkFrame(self, fg_color="transparent")
        filter_frame.pack(fill="x", padx=8)

        quick_types = [
            ("🖼️", "Images",    "Image"),
            ("🎬", "Videos",    "Video"),
            ("📄", "Documents", "Document"),
            ("🗜️", "Archives",  "Archive"),
            ("💻", "Code",      "Code"),
        ]
        for icon, label, ftype in quick_types:
            btn = self._make_filter_button(filter_frame, icon, label, ftype)
            btn.pack(fill="x", pady=1)

        # ── Version at bottom ──
        ctk.CTkLabel(
            self,
            text=f"v{VERSION}",
            font=FONTS["small"],
            text_color=COLORS["text_muted"],
        ).pack(side="bottom", pady=10)

        # Mark Search as active
        self._set_active("search")

    # ── Button factory ─────────────────────────────────────────────────────

    def _make_nav_button(self, parent, icon, label, key):
        frame = ctk.CTkFrame(
            parent,
            fg_color="transparent",
            corner_radius=8,
            cursor="hand2",
        )

        icon_lbl = ctk.CTkLabel(frame, text=icon, font=("Segoe UI Emoji", 14), width=30)
        icon_lbl.pack(side="left", padx=(10, 4), pady=8)

        text_lbl = ctk.CTkLabel(
            frame, text=label, font=FONTS["subhead"], text_color=COLORS["text_secondary"]
        )
        text_lbl.pack(side="left", pady=8)

        # Bind clicks on frame and both labels
        for widget in (frame, icon_lbl, text_lbl):
            widget.bind("<Button-1>", lambda e, k=key: self._on_click(k))
            widget.bind("<Enter>",   lambda e, f=frame, k=key: self._on_hover(f, k, True))
            widget.bind("<Leave>",   lambda e, f=frame, k=key: self._on_hover(f, k, False))

        frame._text_lbl = text_lbl   # store ref for colour changes
        return frame

    def _make_filter_button(self, parent, icon, label, ftype):
        frame = ctk.CTkFrame(
            parent, fg_color="transparent", corner_radius=6, cursor="hand2"
        )
        ctk.CTkLabel(frame, text=icon, font=("Segoe UI Emoji", 11), width=26).pack(
            side="left", padx=(8, 2), pady=5
        )
        ctk.CTkLabel(
            frame, text=label, font=FONTS["small"], text_color=COLORS["text_secondary"]
        ).pack(side="left", pady=5)

        for widget in frame.winfo_children() + [frame]:
            widget.bind("<Button-1>", lambda e, ft=ftype: self.on_navigate("filter", ft))
        frame.bind("<Enter>", lambda e, f=frame: f.configure(fg_color=COLORS["bg_hover"]))
        frame.bind("<Leave>", lambda e, f=frame: f.configure(fg_color="transparent"))
        return frame

    # ── Interaction ────────────────────────────────────────────────────────

    def _on_click(self, key):
        self._set_active(key)
        self.on_navigate(key)

    def _on_hover(self, frame, key, entering):
        if key != self._active:
            frame.configure(fg_color=COLORS["bg_hover"] if entering else "transparent")

    def _set_active(self, key):
        # Reset old
        if self._active in self._buttons:
            old = self._buttons[self._active]
            old.configure(fg_color="transparent")
            if hasattr(old, "_text_lbl"):
                old._text_lbl.configure(text_color=COLORS["text_secondary"])

        # Highlight new
        self._active = key
        if key in self._buttons:
            new = self._buttons[key]
            new.configure(fg_color=COLORS["bg_selected"])
            if hasattr(new, "_text_lbl"):
                new._text_lbl.configure(text_color=COLORS["accent"])

    def set_page(self, key):
        self._set_active(key)
