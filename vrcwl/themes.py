"""テーマ（配色）の定義。各テーマは色名→カラーコードの辞書。"""

# 設定の「外観」での並び順：ライトテーマを先に、ダークテーマを後に
THEME_ORDER = ["material_light", "light_cool", "light_warm", "light_mint",
               "material_dark", "dark_purple", "dark_ocean", "dark_forest"]
THEMES = {
    # 画像のライトテーマ（Material You 風ブルー）
    "material_light": dict(
        BG="#f9f9ff", PANEL="#eeedf6", CARD="#f9f9ff", CARD_ALT="#f1f0f9",
        CARD_DARK="#e2e1ee", PH="#dfdeef", FIELD="#ffffff", BORDER="#c4c6d0",
        TEXT="#1d1b20", MUTED="#5f5e69", ACCENT="#2d5ea8", ACCENT_HOVER="#4170ba",
        ACCENT_TEXT="#ffffff", ACCENT_2="#2d5ea8", GOLD="#c78a00",
        BTN="#dfdeef", BTN_HOVER="#d0d0e2", SEL="#d7e2ff", SEL_TEXT="#001b3e",
        DANGER="#ba1a1a"),
    # 上と同じ青を基調にしたダークテーマ
    "material_dark": dict(
        BG="#121318", PANEL="#1d1e24", CARD="#1b1b21", CARD_ALT="#1f2026",
        CARD_DARK="#0e0f14", PH="#2a2b32", FIELD="#1b1b21", BORDER="#44474e",
        TEXT="#e3e2e9", MUTED="#a9abb5", ACCENT="#aac7ff", ACCENT_HOVER="#c4d7ff",
        ACCENT_TEXT="#002f65", ACCENT_2="#aac7ff", GOLD="#ffd166",
        BTN="#33343b", BTN_HOVER="#43444c", SEL="#264777", SEL_TEXT="#d7e2ff",
        DANGER="#ffb4ab"),
    "dark_purple": dict(
        BG="#0f1117", PANEL="#171a22", CARD="#1f232d", CARD_ALT="#1a1e27",
        CARD_DARK="#12141a", PH="#262b36", FIELD="#1f232d", BORDER="#2b303c",
        TEXT="#eef1f8", MUTED="#8d96a8", ACCENT="#7c5cff", ACCENT_HOVER="#9279ff",
        ACCENT_TEXT="#ffffff", ACCENT_2="#22d3ee", GOLD="#ffd166",
        BTN="#2a303d", BTN_HOVER="#3a4254", SEL="#3a3070", SEL_TEXT="#e8e0ff",
        DANGER="#ef4444"),
    "dark_ocean": dict(
        BG="#0b1320", PANEL="#111c2e", CARD="#17243a", CARD_ALT="#132036",
        CARD_DARK="#0a101b", PH="#1c2b44", FIELD="#17243a", BORDER="#26364f",
        TEXT="#e8f1fb", MUTED="#8aa0ba", ACCENT="#0ea5e9", ACCENT_HOVER="#38bdf8",
        ACCENT_TEXT="#ffffff", ACCENT_2="#5eead4", GOLD="#ffd166",
        BTN="#22324b", BTN_HOVER="#2f4466", SEL="#17476e", SEL_TEXT="#d6edff",
        DANGER="#ef4444"),
    "dark_forest": dict(
        BG="#0d1411", PANEL="#131d18", CARD="#1a2720", CARD_ALT="#16221b",
        CARD_DARK="#0a100d", PH="#1f3027", FIELD="#1a2720", BORDER="#2a3d33",
        TEXT="#e9f5ee", MUTED="#8fa89a", ACCENT="#059669", ACCENT_HOVER="#10b981",
        ACCENT_TEXT="#ffffff", ACCENT_2="#a3e635", GOLD="#ffd166",
        BTN="#25362d", BTN_HOVER="#34493e", SEL="#1d5c45", SEL_TEXT="#d6f6e6",
        DANGER="#ef4444"),
    "light_cool": dict(
        BG="#f3f4f8", PANEL="#ffffff", CARD="#ffffff", CARD_ALT="#f7f8fb",
        CARD_DARK="#e5e7ee", PH="#dfe2ec", FIELD="#ffffff", BORDER="#d8dbe5",
        TEXT="#1f2430", MUTED="#6b7385", ACCENT="#6d4aff", ACCENT_HOVER="#8466ff",
        ACCENT_TEXT="#ffffff", ACCENT_2="#0891b2", GOLD="#d99a00",
        BTN="#e6e8f0", BTN_HOVER="#d5d9e6", SEL="#e6defe", SEL_TEXT="#2b1b6b",
        DANGER="#dc2626"),
    "light_warm": dict(
        BG="#faf4ea", PANEL="#fffaf2", CARD="#ffffff", CARD_ALT="#fdf7ee",
        CARD_DARK="#efe5d4", PH="#eadfca", FIELD="#ffffff", BORDER="#e6d9c3",
        TEXT="#3a2f22", MUTED="#8a7a65", ACCENT="#f97316", ACCENT_HOVER="#fb923c",
        ACCENT_TEXT="#ffffff", ACCENT_2="#b45309", GOLD="#d97706",
        BTN="#f0e6d4", BTN_HOVER="#e6d8bf", SEL="#ffe3cc", SEL_TEXT="#5c2f00",
        DANGER="#dc2626"),
    "light_mint": dict(
        BG="#eef7f5", PANEL="#ffffff", CARD="#ffffff", CARD_ALT="#f4faf8",
        CARD_DARK="#d9ece7", PH="#d2e8e2", FIELD="#ffffff", BORDER="#cfe3de",
        TEXT="#173530", MUTED="#5f8078", ACCENT="#0d9488", ACCENT_HOVER="#14b8a6",
        ACCENT_TEXT="#ffffff", ACCENT_2="#0f766e", GOLD="#d99a00",
        BTN="#dcefea", BTN_HOVER="#c8e4dd", SEL="#d0efe9", SEL_TEXT="#00352f",
        DANGER="#dc2626"),
}


def is_light_theme(theme_id):
    """背景が明るいテーマ（ライトテーマ）か。背景色の明るさで決める。"""
    bg = THEMES[theme_id]["BG"].lstrip("#")
    r, g, b = (int(bg[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b > 128
