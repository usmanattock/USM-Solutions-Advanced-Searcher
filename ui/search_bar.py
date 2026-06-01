"""
Advanced Search Bar v2 - Intelligent, predictive, enterprise-grade
USM Solutions Advanced Searcher

Features:
- Real-time debounced search
- Smart autocomplete dropdown
- Recent + saved searches
- Tag-based search (#tag)
- Extension quick-filter (@.pdf)
- Fuzzy matching suggestions
- Keyboard navigation (↑ ↓ Enter Esc)
- Search mode indicator (filename / content / both)
"""

import re
import tkinter as tk
import customtkinter as ctk
from typing import Callable, List, Optional

from ui.theme import COLORS, FONTS


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fuzzy_match(query: str, candidate: str) -> bool:
    """Simple fuzzy: all query chars appear in order in candidate."""
    q = query.lower()
    c = candidate.lower()
    qi = 0
    for ch in c:
        if qi < len(q) and ch == q[qi]:
            qi += 1
    return qi == len(q)


SEARCH_MODES = {
    "🔍 All":      "all",
    "📄 Name":     "name",
    "📝 Content":  "content",
    "🏷 Tag":      "tag",
}


class SmartSearchBar(ctk.CTkFrame):
    """
    Enterprise-grade search bar with:
    - Mode selector (All / Name / Content / Tag)
    - Animated input with live suggestions
    - Keyboard-navigable dropdown (history + autocomplete)
    - Token badges for active filters
    - Save-search button
    """

    DEBOUNCE_MS = 250     # ms after last keystroke before triggering search

    def __init__(
        self,
        master,
        on_search: Callable[[str, str], None],   # (query, mode)
        on_clear:  Callable = None,
        db=None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.on_search = on_search
        self.on_clear  = on_clear or (lambda: None)
        self.db        = db

        self._after_id = None
        self._history:     List[str] = []
        self._suggestions: List[str] = []
        self._dropdown_items: List[str] = []
        self._dropdown_sel   = -1
        self._mode_var = tk.StringVar(value="🔍 All")

        self._build()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        self.columnconfigure(1, weight=1)

        # ── Mode selector ──
        mode_frame = ctk.CTkFrame(
            self, fg_color=COLORS["bg_card"], corner_radius=10,
        )
        mode_frame.grid(row=0, column=0, padx=(0, 6), sticky="ew")

        ctk.CTkSegmentedButton(
            mode_frame,
            values=list(SEARCH_MODES.keys()),
            variable=self._mode_var,
            fg_color=COLORS["bg_hover"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_card"],
            unselected_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=("Segoe UI", 9, "bold"),
            height=44,
            command=self._on_mode_change,
        ).pack(padx=4, pady=4)

        # ── Main input frame ──
        self._input_frame = ctk.CTkFrame(
            self,
            fg_color=COLORS["bg_card"],
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
        )
        self._input_frame.grid(row=0, column=1, sticky="ew")
        self._input_frame.columnconfigure(1, weight=1)

        # Search icon
        self._icon_lbl = ctk.CTkLabel(
            self._input_frame,
            text="🔍",
            font=("Segoe UI Emoji", 15),
            text_color=COLORS["accent"],
            width=36,
        )
        self._icon_lbl.grid(row=0, column=0, padx=(10, 2))

        # Text variable + entry
        self._var = tk.StringVar()
        self.entry = ctk.CTkEntry(
            self._input_frame,
            textvariable=self._var,
            placeholder_text="Type to search… ( use #tag or @.ext for smart filters )",
            font=("Segoe UI", 12),
            fg_color="transparent",
            border_width=0,
            text_color=COLORS["text_primary"],
            placeholder_text_color=COLORS["text_muted"],
            height=44,
        )
        self.entry.grid(row=0, column=1, sticky="ew", padx=4)

        # Mode hint badge
        self._mode_hint = ctk.CTkLabel(
            self._input_frame,
            text="ALL",
            font=("Segoe UI", 8, "bold"),
            text_color=COLORS["accent"],
            fg_color=COLORS["bg_selected"],
            corner_radius=4,
            width=52,
            height=20,
        )
        self._mode_hint.grid(row=0, column=2, padx=4)

        # Clear button
        self._clear_btn = ctk.CTkButton(
            self._input_frame,
            text="✕",
            width=32, height=32,
            fg_color="transparent",
            hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_muted"],
            font=("Segoe UI", 11, "bold"),
            command=self._clear,
        )
        self._clear_btn.grid(row=0, column=3, padx=(0, 6))

        # ── Right action buttons ──
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.grid(row=0, column=2, padx=(6, 0), sticky="ew")

        self._search_btn = ctk.CTkButton(
            btns,
            text="Search",
            width=90, height=44,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            font=("Segoe UI", 11, "bold"),
            corner_radius=10,
            command=self._trigger_search,
        )
        self._search_btn.pack(side="left", padx=(0, 4))

        self._save_btn = ctk.CTkButton(
            btns,
            text="⭐",
            width=40, height=44,
            fg_color=COLORS["bg_card"],
            hover_color=COLORS["bg_hover"],
            text_color=COLORS["accent4"],
            font=("Segoe UI Emoji", 14),
            corner_radius=10,
            command=self._save_search,
        )
        self._save_btn.pack(side="left")

        # ── Bindings ──
        self._var.trace_add("write", self._on_type)
        self.entry.bind("<Return>",    lambda e: self._trigger_search())
        self.entry.bind("<Escape>",    lambda e: self._clear())
        self.entry.bind("<Down>",      lambda e: self._nav_dropdown(1))
        self.entry.bind("<Up>",        lambda e: self._nav_dropdown(-1))
        self.entry.bind("<FocusIn>",   lambda e: self._on_focus_in())
        self.entry.bind("<FocusOut>",  lambda e: self.after(200, self._hide_dropdown))
        self._input_frame.bind("<Button-1>", lambda e: self.entry.focus())

    # ── Public API ─────────────────────────────────────────────────────────

    def set_history(self, history: List[str]):
        self._history = list(history)

    def get_query(self) -> str:
        return self._var.get().strip()

    def get_mode(self) -> str:
        return SEARCH_MODES.get(self._mode_var.get(), "all")

    def set_query(self, text: str):
        self._var.set(text)
        self.entry.focus()

    def set_focus(self):
        self.entry.focus()

    def refresh_theme(self):
        if hasattr(self, "_dropdown"):
            try:
                mode = 0 if ctk.get_appearance_mode() == "Light" else 1
                bg = COLORS["bg_card"][mode] if isinstance(COLORS["bg_card"], tuple) else COLORS["bg_card"]
                fg = COLORS["text_secondary"][mode] if isinstance(COLORS["text_secondary"], tuple) else COLORS["text_secondary"]
                border = COLORS["border"][mode] if isinstance(COLORS["border"], tuple) else COLORS["border"]
                
                self._dropdown.configure(bg=bg)
                # Find children
                for child in self._dropdown.winfo_children():
                    if isinstance(child, tk.Frame): # The border frame
                        child.configure(bg=border)
                        for inner in child.winfo_children():
                            if isinstance(inner, tk.Canvas):
                                inner.configure(bg=bg)
                                # Update labels
                                for lbl in inner.winfo_children():
                                    if isinstance(lbl, tk.Label):
                                        lbl.configure(bg=bg, fg=fg)
            except Exception:
                pass

    # ── Typing + debounce ─────────────────────────────────────────────────

    def _on_type(self, *_):
        if self._after_id:
            self.after_cancel(self._after_id)
        query = self._var.get().strip()

        # Highlight border when typing
        self._input_frame.configure(border_color=COLORS["accent"] if query else COLORS["border"])

        # Build dropdown in background
        self._build_dropdown_items(query)

        self._after_id = self.after(self.DEBOUNCE_MS, self._trigger_search)

    def _on_mode_change(self, mode_label):
        mode_short = mode_label.split()[-1].upper()
        self._mode_hint.configure(text=mode_short)
        self._trigger_search()

    def _trigger_search(self):
        query = self._var.get().strip()
        mode  = self.get_mode()

        # Parse special prefixes
        query, mode = self._parse_smart_prefixes(query, mode)

        self._hide_dropdown()
        self.on_search(query, mode)

    def _parse_smart_prefixes(self, query: str, mode: str):
        """
        #tag  → tag search
        @.pdf → extension filter (passed through as special prefix)
        content: → force content mode
        name:   → force name mode
        """
        if query.startswith("#"):
            return query[1:].strip(), "tag"
        if query.startswith("@"):
            return query[1:].strip(), "ext"
        if query.lower().startswith("content:"):
            return query[8:].strip(), "content"
        if query.lower().startswith("name:"):
            return query[5:].strip(), "name"
        return query, mode

    def _clear(self):
        self._var.set("")
        self._input_frame.configure(border_color=COLORS["border"])
        self._hide_dropdown()
        self.on_clear()
        self.entry.focus()

    # ── Smart dropdown ─────────────────────────────────────────────────────

    def _build_dropdown_items(self, query: str):
        items = []

        if not query:
            # Show recent searches
            items = [(f"🕐 {h}", h) for h in self._history[:8]]
        else:
            q_lower = query.lower()
            # Recent searches matching prefix
            hist_matches = [
                (f"🕐 {h}", h) for h in self._history
                if q_lower in h.lower()
            ][:4]

            # Filename suggestions from DB
            suggestions = []
            if self.db and len(query) >= 2:
                try:
                    raw = self.db.get_suggestions(query, limit=6)
                    suggestions = [(f"📄 {s}", s) for s in raw if s.lower() != query.lower()]
                except Exception:
                    pass

            # Extension hints
            ext_hints = []
            if query.startswith(".") or query.startswith("@"):
                ext = query.lstrip("@")
                try:
                    raw_exts = self.db.get_extension_suggestions(ext, ) if self.db else []
                    ext_hints = [(f"🔖 {e}", e) for e in raw_exts[:3]]
                except Exception:
                    pass

            # Smart prefix hints
            prefix_hints = []
            if not query.startswith("#") and not query.startswith("@"):
                prefix_hints = [
                    (f"💡 Search name: {query}", f"name:{query}"),
                    (f"💡 Search content: {query}", f"content:{query}"),
                    (f"💡 Search tag: #{query}", f"#{query}"),
                ][:2]

            items = hist_matches + ext_hints + suggestions + prefix_hints

        self._dropdown_items = [val for _, val in items]
        self._dropdown_labels = [lbl for lbl, _ in items]
        self._dropdown_sel = -1

        if items:
            self._show_dropdown(items)
        else:
            self._hide_dropdown()

    def _show_dropdown(self, items: List[tuple]):
        self._hide_dropdown()
        if not items:
            return

        # Position below entry
        try:
            x = self.entry.winfo_rootx() - 6
            y = self.entry.winfo_rooty() + self.entry.winfo_height() + 4
            w = self._input_frame.winfo_width() + 6
        except Exception:
            return

        h = min(len(items) * 34 + 8, 320)

        self._dropdown = tk.Toplevel(self)
        self._dropdown.wm_overrideredirect(True)
        from ui.theme import get_color
        bg = get_color("bg_card")
        self._dropdown.configure(bg=bg)
        self._dropdown.geometry(f"{w}x{h}+{x}+{y}")
        self._dropdown.wm_attributes("-topmost", True)

        # Rounded border frame
        border = tk.Frame(self._dropdown, bg=get_color("border"), bd=1)
        border.pack(fill="both", expand=True, padx=1, pady=1)

        canvas = tk.Canvas(border, bg=bg, highlightthickness=0)
        canvas.pack(fill="both", expand=True)

        self._dd_btns = []
        fg = get_color("text_secondary")
        for i, (label, value) in enumerate(items):
            btn = tk.Label(
                canvas,
                text=f"  {label}",
                bg=bg,
                fg=fg,
                font=("Segoe UI", 10),
                anchor="w",
                cursor="hand2",
                height=1,
                padx=8,
            )
            btn.pack(fill="x", pady=1)
            btn.bind("<Button-1>", lambda e, v=value: self._select_dropdown(v))
            btn.bind("<Enter>",    lambda e, b=btn, idx=i: self._highlight_btn(b, idx, True))
            btn.bind("<Leave>",    lambda e, b=btn, idx=i: self._highlight_btn(b, idx, False))
            self._dd_btns.append(btn)

    def _highlight_btn(self, btn, idx, entering):
        self._dropdown_sel = idx if entering else -1
        btn.configure(
            bg=COLORS["bg_selected"] if entering else COLORS["bg_card"],
            fg=COLORS["text_primary"] if entering else COLORS["text_secondary"],
        )

    def _select_dropdown(self, value: str):
        self._var.set(value)
        self._hide_dropdown()
        self._trigger_search()

    def _nav_dropdown(self, direction: int):
        if not hasattr(self, "_dd_btns") or not self._dd_btns:
            return
        new_sel = max(0, min(len(self._dd_btns) - 1,
                              self._dropdown_sel + direction))
        if 0 <= self._dropdown_sel < len(self._dd_btns):
            self._dd_btns[self._dropdown_sel].configure(
                bg=COLORS["bg_card"], fg=COLORS["text_secondary"])
        self._dropdown_sel = new_sel
        self._dd_btns[new_sel].configure(
            bg=COLORS["bg_selected"], fg=COLORS["text_primary"])
        # Update entry to show selection
        if 0 <= new_sel < len(self._dropdown_items):
            self._var.set(self._dropdown_items[new_sel])

    def _hide_dropdown(self):
        if hasattr(self, "_dropdown"):
            try:
                self._dropdown.destroy()
            except Exception:
                pass

    def _on_focus_in(self):
        query = self._var.get().strip()
        self._build_dropdown_items(query)
        self._input_frame.configure(border_color=COLORS["accent"])

    # ── Save search ────────────────────────────────────────────────────────

    def _save_search(self):
        query = self._var.get().strip()
        if not query:
            return
        if not self.db:
            return
        dlg = ctk.CTkInputDialog(
            text=f"Save search '{query}' as:",
            title="Save Search"
        )
        name = dlg.get_input()
        if name:
            self.db.save_search(name.strip(), query)
            # Pulse button to confirm
            self._save_btn.configure(fg_color=COLORS["accent3"])
            self.after(1000, lambda: self._save_btn.configure(fg_color=COLORS["bg_card"]))
