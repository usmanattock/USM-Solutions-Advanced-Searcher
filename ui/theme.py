"""
Theme and Style Constants
USM Solutions Advanced Searcher
"""

# ── Colour Palette ─────────────────────────────────────────────────────────────
COLORS = {
    # Backgrounds
    "bg_darkest":  ("#F8FAFC", "#0A0D14"),
    "bg_dark":     ("#F1F5F9", "#0F1320"),
    "bg_card":     ("#FFFFFF", "#151929"),
    "bg_sidebar":  ("#E2E8F0", "#101828"),
    "bg_hover":    ("#CBD5E1", "#1E2A3A"),
    "bg_selected": ("#BFDBFE", "#1A2744"),

    # Accents
    "accent":      ("#3B82F6", "#3B82F6"),      # electric blue
    "accent_hover":("#60A5FA", "#60A5FA"),
    "accent_glow": ("#1D4ED8", "#1D4ED8"),
    "accent2":     ("#8B5CF6", "#8B5CF6"),      # violet
    "accent3":     ("#10B981", "#10B981"),      # emerald
    "accent4":     ("#F59E0B", "#F59E0B"),      # amber
    "danger":      ("#EF4444", "#EF4444"),
    "warning":     ("#F59E0B", "#F59E0B"),
    "success":     ("#10B981", "#10B981"),

    # Text
    "text_primary":   ("#0F172A", "#F1F5F9"),
    "text_secondary": ("#475569", "#94A3B8"),
    "text_muted":     ("#64748B", "#475569"),
    "text_accent":    ("#2563EB", "#60A5FA"),

    # Borders
    "border":         ("#E2E8F0", "#1E293B"),
    "border_focus":   ("#3B82F6", "#3B82F6"),

    # Table
    "table_row_even": ("#FFFFFF", "#151929"),
    "table_row_odd":  ("#F8FAFC", "#111623"),
    "table_header":   ("#F1F5F9", "#0F1320"),
    "table_selected": ("#DBEAFE", "#1E3A5F"),
}


def get_color(color_key):
    """Helper for standard tkinter widgets (non-ctk)."""
    import customtkinter as ctk
    val = COLORS.get(color_key)
    if not isinstance(val, tuple):
        return val
    mode = 0 if ctk.get_appearance_mode() == "Light" else 1
    return val[mode]

# ── Fonts ─────────────────────────────────────────────────────────────────────
FONTS = {
    "title":    ("Segoe UI", 22, "bold"),
    "heading":  ("Segoe UI", 14, "bold"),
    "subhead":  ("Segoe UI", 11, "bold"),
    "body":     ("Segoe UI", 10),
    "small":    ("Segoe UI", 9),
    "mono":     ("Consolas", 9),
    "icon":     ("Segoe UI Emoji", 14),
}

# ── Sizes ─────────────────────────────────────────────────────────────────────
SIDEBAR_WIDTH    = 220
PREVIEW_WIDTH    = 280
STATUS_BAR_H     = 28
TOOLBAR_H        = 50
ROW_HEIGHT       = 30
PAGE_SIZE        = 200   # results per page

# ── File type icons (emoji) ───────────────────────────────────────────────────
TYPE_ICONS = {
    "Image":      "🖼️",
    "Video":      "🎬",
    "Audio":      "🎵",
    "Document":   "📄",
    "Archive":    "🗜️",
    "Executable": "⚙️",
    "Code":       "💻",
    "Font":       "🔤",
    "Database":   "🗄️",
    "Other":      "📁",
}

TYPE_COLORS = {
    "Image":      "#3B82F6",
    "Video":      "#8B5CF6",
    "Audio":      "#EC4899",
    "Document":   "#10B981",
    "Archive":    "#F59E0B",
    "Executable": "#EF4444",
    "Code":       "#06B6D4",
    "Font":       "#84CC16",
    "Database":   "#F97316",
    "Other":      "#94A3B8",
}

APP_NAME = "USM Solutions Advanced Searcher"
VERSION  = "1.0.0"
