# ============================================================
# buildozer.spec — Торговое королевство
# Версии Android-инструментов ЗАКРЕПЛЕНЫ — не удаляйте эти строки!
# ============================================================
[app]
title = Торговое королевство
package.name = tradekingdom
package.domain = org.example.tradekingdom
source.dir = .
source.include_exts = py,png,jpg,kv,json,ttf
version = 0.1.0
requirements = python3,kivy==2.3.0
orientation = portrait
fullscreen = 0

# --- закреплённые версии инструментов сборки ---
android.api = 34
android.minapi = 24
android.build_tools_version = 34.0.0
android.archs = arm64-v8a

# Иконка 512x512 PNG (по умолчанию — нет):
# icon.filename = icon.png
presplash.filename =
log_level = 2

# Разрешений минимум: интернет нужен только для будущего облака сохранений.
android.permissions = INTERNET

[buildozer]
log_level = 2
warn_on_root = 1
