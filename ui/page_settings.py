"""
Settings Page - Scan locations, exclusions, preferences
USM Solutions Advanced Searcher
"""

import os
import json
import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
from ui.theme import COLORS, FONTS


class SettingsPage(ctk.CTkFrame):
    """Settings panel for scan paths, exclusions, and preferences."""

    def __init__(self, master, db, on_scan_start=None, on_scan_pause=None,
                 on_scan_resume=None, on_scan_stop=None, scanner=None, **kwargs):
        super().__init__(master, fg_color=COLORS["bg_dark"], corner_radius=0, **kwargs)
        self.db = db
        self.on_scan_start  = on_scan_start  or (lambda paths, hashes: None)
        self.on_scan_pause  = on_scan_pause  or (lambda: None)
        self.on_scan_resume = on_scan_resume or (lambda: None)
        self.on_scan_stop   = on_scan_stop   or (lambda: None)
        self.scanner        = scanner
        self._scan_paths: list = []
        self._excluded: list  = []
        self._build()
        self._load_settings()

    # ── Build ──────────────────────────────────────────────────────────────

    def _build(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", label_text="")
        scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(scroll, text="⚙️  Settings", font=("Segoe UI", 20, "bold"),
                     text_color=COLORS["text_primary"]).pack(anchor="w", padx=24, pady=(20, 16))

        # ── SCAN LOCATIONS ──
        self._section(scroll, "📁 Scan Locations")
        sp_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        sp_frame.pack(fill="x", padx=24, pady=4)

        btn_row = ctk.CTkFrame(sp_frame, fg_color="transparent")
        btn_row.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(btn_row, text="+ Add Folder", width=110, height=32,
                      fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                      font=FONTS["small"], corner_radius=8,
                      command=self._add_scan_path).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btn_row, text="+ Add Drive", width=100, height=32,
                      fg_color=COLORS["bg_hover"], hover_color=COLORS["bg_selected"],
                      text_color=COLORS["text_primary"], font=FONTS["small"],
                      corner_radius=8, command=self._add_drive).pack(side="left")

        self._paths_frame = ctk.CTkFrame(sp_frame, fg_color="transparent")
        self._paths_frame.pack(fill="x", padx=12, pady=(0, 8))

        # ── EXCLUDED FOLDERS ──
        self._section(scroll, "🚫 Excluded Folders")
        ex_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        ex_frame.pack(fill="x", padx=24, pady=4)
        ctk.CTkButton(ex_frame, text="+ Exclude Folder", width=120, height=32,
                      fg_color=COLORS["bg_hover"], hover_color=COLORS["bg_selected"],
                      text_color=COLORS["text_primary"], font=FONTS["small"],
                      corner_radius=8, command=self._add_excluded).pack(anchor="w", padx=12, pady=8)
        self._excl_frame = ctk.CTkFrame(ex_frame, fg_color="transparent")
        self._excl_frame.pack(fill="x", padx=12, pady=(0, 8))

        # ── SCAN OPTIONS ──
        self._section(scroll, "🔧 Scan Options")
        opts = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        opts.pack(fill="x", padx=24, pady=4)

        self._hash_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(opts, text="Compute file hashes (enables duplicate detection — slower)",
                        variable=self._hash_var,
                        fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                        font=FONTS["body"], text_color=COLORS["text_secondary"],
                        checkmark_color=COLORS["text_primary"]).pack(anchor="w", padx=16, pady=10)

        self._autostart_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(opts, text="Auto-start indexing on application launch",
                        variable=self._autostart_var,
                        fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                        font=FONTS["body"], text_color=COLORS["text_secondary"],
                        checkmark_color=COLORS["text_primary"]).pack(anchor="w", padx=16, pady=(0, 10))

        # ── SCAN CONTROLS ──
        self._section(scroll, "▶ Scan Controls")
        ctrl = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        ctrl.pack(fill="x", padx=24, pady=4)

        btn_row2 = ctk.CTkFrame(ctrl, fg_color="transparent")
        btn_row2.pack(fill="x", padx=12, pady=12)

        self._start_btn = ctk.CTkButton(
            btn_row2, text="▶ Start Scan", height=38, width=130,
            fg_color=COLORS["accent3"], hover_color="#059669",
            font=FONTS["subhead"], corner_radius=8, command=self._start_scan)
        self._start_btn.pack(side="left", padx=(0, 8))

        self._pause_btn = ctk.CTkButton(
            btn_row2, text="⏸ Pause", height=38, width=100,
            fg_color=COLORS["accent4"], hover_color="#D97706",
            font=FONTS["subhead"], corner_radius=8, command=self._pause_scan,
            state="disabled")
        self._pause_btn.pack(side="left", padx=(0, 8))

        self._stop_btn = ctk.CTkButton(
            btn_row2, text="⏹ Stop", height=38, width=100,
            fg_color=COLORS["danger"], hover_color="#C53030",
            font=FONTS["subhead"], corner_radius=8, command=self._stop_scan,
            state="disabled")
        self._stop_btn.pack(side="left")

        self._scan_status = ctk.CTkLabel(
            ctrl, text="", font=FONTS["small"], text_color=COLORS["text_muted"])
        self._scan_status.pack(anchor="w", padx=16, pady=(0, 8))

        # ── THEME ──
        self._section(scroll, "🎨 Appearance")
        theme_frame = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        theme_frame.pack(fill="x", padx=24, pady=(4, 4))
        trow = ctk.CTkFrame(theme_frame, fg_color="transparent")
        trow.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(trow, text="Theme:", font=FONTS["body"],
                     text_color=COLORS["text_secondary"]).pack(side="left", padx=(0, 10))
        self._theme_var = tk.StringVar(value="Dark")
        ctk.CTkSegmentedButton(
            trow,
            values=["Dark", "Light", "System"],
            variable=self._theme_var,
            fg_color=COLORS["bg_hover"],
            selected_color=COLORS["accent"],
            selected_hover_color=COLORS["accent_hover"],
            unselected_color=COLORS["bg_hover"],
            unselected_hover_color=COLORS["bg_card"],
            text_color=COLORS["text_primary"],
            font=FONTS["small"],
            command=self._change_theme,
        ).pack(side="left")

        # ── MAINTENANCE ──
        self._section(scroll, "🛠️ Maintenance")
        maint = ctk.CTkFrame(scroll, fg_color=COLORS["bg_card"], corner_radius=12)
        maint.pack(fill="x", padx=24, pady=(4, 20))
        mrow = ctk.CTkFrame(maint, fg_color="transparent")
        mrow.pack(fill="x", padx=12, pady=12)
        ctk.CTkButton(mrow, text="🧹 Clear Thumbnail Cache", height=34,
                      fg_color=COLORS["bg_hover"], hover_color=COLORS["bg_selected"],
                      text_color=COLORS["text_primary"], font=FONTS["small"],
                      corner_radius=8, command=self._clear_cache).pack(side="left", padx=(0, 8))
        ctk.CTkButton(mrow, text="🗑️ Remove Missing Files", height=34,
                      fg_color=COLORS["bg_hover"], hover_color=COLORS["bg_selected"],
                      text_color=COLORS["text_primary"], font=FONTS["small"],
                      corner_radius=8, command=self._remove_missing).pack(side="left")

        # ── SAVE ──
        ctk.CTkButton(scroll, text="💾 Save Settings", height=42, width=160,
                      fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
                      font=FONTS["heading"], corner_radius=10,
                      command=self._save_settings).pack(pady=(8, 24))

    def _section(self, parent, title):
        ctk.CTkLabel(parent, text=title, font=FONTS["subhead"],
                     text_color=COLORS["text_secondary"]).pack(anchor="w", padx=24, pady=(14, 4))

    # ── Scan paths ──────────────────────────────────────────────────────────

    def _add_scan_path(self):
        path = filedialog.askdirectory(title="Select Folder to Scan")
        if path and path not in self._scan_paths:
            self._scan_paths.append(path)
            self._refresh_paths()

    def _add_drive(self):
        drives = [f"{l}:\\" for l in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{l}:\\")]
        if not drives:
            return
        dlg = ctk.CTkInputDialog(text="Enter drive letter (e.g. C):", title="Add Drive")
        letter = dlg.get_input()
        if letter:
            path = f"{letter.strip().upper()}:\\"
            if os.path.exists(path) and path not in self._scan_paths:
                self._scan_paths.append(path)
                self._refresh_paths()

    def _add_excluded(self):
        path = filedialog.askdirectory(title="Select Folder to Exclude")
        if path and path not in self._excluded:
            self._excluded.append(path)
            self._refresh_excluded()

    def _refresh_paths(self):
        for w in self._paths_frame.winfo_children():
            w.destroy()
        for path in self._scan_paths:
            r = ctk.CTkFrame(self._paths_frame, fg_color="transparent")
            r.pack(fill="x", pady=2)
            ctk.CTkLabel(r, text=f"📁 {path}", font=FONTS["small"],
                         text_color=COLORS["text_secondary"], anchor="w").pack(side="left", fill="x", expand=True)
            ctk.CTkButton(r, text="✕", width=28, height=24,
                          fg_color="transparent", hover_color=COLORS["danger"],
                          text_color=COLORS["text_muted"], font=("Segoe UI", 10),
                          command=lambda p=path: self._remove_path(p)).pack(side="right")

    def _refresh_excluded(self):
        for w in self._excl_frame.winfo_children():
            w.destroy()
        for path in self._excluded:
            r = ctk.CTkFrame(self._excl_frame, fg_color="transparent")
            r.pack(fill="x", pady=2)
            ctk.CTkLabel(r, text=f"🚫 {path}", font=FONTS["small"],
                         text_color=COLORS["warning"], anchor="w").pack(side="left", fill="x", expand=True)
            ctk.CTkButton(r, text="✕", width=28, height=24,
                          fg_color="transparent", hover_color=COLORS["danger"],
                          text_color=COLORS["text_muted"], font=("Segoe UI", 10),
                          command=lambda p=path: self._remove_excluded(p)).pack(side="right")

    def _remove_path(self, path):
        self._scan_paths.remove(path)
        self._refresh_paths()

    def _remove_excluded(self, path):
        self._excluded.remove(path)
        self._refresh_excluded()

    # ── Scan controls ───────────────────────────────────────────────────────

    def _start_scan(self):
        if not self._scan_paths:
            messagebox.showwarning("No Paths", "Add at least one scan location first.")
            return
        self._save_settings()
        self._start_btn.configure(state="disabled")
        self._pause_btn.configure(state="normal")
        self._stop_btn.configure(state="normal")
        self._scan_status.configure(text="Scanning…", text_color=COLORS["accent"])
        self.on_scan_start(self._scan_paths, self._hash_var.get())

    def _pause_scan(self):
        if self.scanner and not self.scanner.is_paused:
            self.scanner.pause()
            self._pause_btn.configure(text="▶ Resume")
            self._scan_status.configure(text="Paused", text_color=COLORS["warning"])
            self.on_scan_pause()
        else:
            if self.scanner:
                self.scanner.resume()
            self._pause_btn.configure(text="⏸ Pause")
            self._scan_status.configure(text="Scanning…", text_color=COLORS["accent"])
            self.on_scan_resume()

    def _stop_scan(self):
        if self.scanner:
            self.scanner.stop()
        self._start_btn.configure(state="normal")
        self._pause_btn.configure(state="disabled", text="⏸ Pause")
        self._stop_btn.configure(state="disabled")
        self._scan_status.configure(text="Stopped", text_color=COLORS["text_muted"])
        self.on_scan_stop()

    def scan_complete(self, count, duration):
        self._start_btn.configure(state="normal")
        self._pause_btn.configure(state="disabled", text="⏸ Pause")
        self._stop_btn.configure(state="disabled")
        self._scan_status.configure(
            text=f"✅ Scan complete: {count:,} files in {duration:.1f}s",
            text_color=COLORS["success"])

    # ── Theme ────────────────────────────────────────────────────────────────

    def _change_theme(self, val):
        mapping = {"Dark": "dark", "Light": "light", "System": "system"}
        mode = mapping.get(val, "dark")
        ctk.set_appearance_mode(mode)
        
        # Notify root app to refresh non-standard widgets
        w = self.master
        while w:
            if hasattr(w, "refresh_theme"):
                # Small delay to let ctk.get_appearance_mode() update its internal state
                self.after(50, w.refresh_theme)
                break
            w = getattr(w, "master", None)

    # ── Maintenance ──────────────────────────────────────────────────────────

    def _clear_cache(self):
        from utils.thumbnails import clear_cache
        clear_cache()
        messagebox.showinfo("Cache Cleared", "Thumbnail cache has been cleared.")

    def _remove_missing(self):
        n = self.db.remove_missing_files()
        messagebox.showinfo("Done", f"Removed {n} stale records from the database.")

    # ── Persistence ──────────────────────────────────────────────────────────

    def _save_settings(self):
        self.db.set_setting("scan_paths", json.dumps(self._scan_paths))
        self.db.set_setting("excluded_paths", json.dumps(self._excluded))
        self.db.set_setting("compute_hashes", str(self._hash_var.get()))
        self.db.set_setting("autostart", str(self._autostart_var.get()))
        self.db.set_setting("theme", self._theme_var.get())

    def _load_settings(self):
        try:
            raw = self.db.get_setting("scan_paths", "[]")
            self._scan_paths = json.loads(raw)
        except Exception:
            self._scan_paths = []

        try:
            raw = self.db.get_setting("excluded_paths", "[]")
            self._excluded = json.loads(raw)
        except Exception:
            self._excluded = []

        self._hash_var.set(self.db.get_setting("compute_hashes", "False") == "True")
        self._autostart_var.set(self.db.get_setting("autostart", "False") == "True")
        theme = self.db.get_setting("theme", "Dark")
        self._theme_var.set(theme)
        self._change_theme(theme)
        self._refresh_paths()
        self._refresh_excluded()

    def get_scan_paths(self):
        return list(self._scan_paths)

    def get_excluded_paths(self):
        return list(self._excluded)

    def get_compute_hashes(self):
        return self._hash_var.get()

    def get_autostart(self):
        return self._autostart_var.get()
