
# ============================================================
# buildozer.spec — Торговое королевство
# Сборка: buildozer -v android debug  (в WSL2/Linux/Docker)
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
android.api = 34
android.minapi = 24
android.archs = arm64-v8a
# Иконка 512x512 PNG (замените на свою, по умолчанию — нет):
# icon.filename = icon.png
presplash.filename =
log_level = 2

# Разрешений минимум: интернет нужен только для будущего облака сохранений.
# Без него можно удалить эту строку целиком.
android.permissions = INTERNET
# На сервере сборки не спрашивать про лицензии:
android.accept_license = yes

[buildozer]
log_level = 2
warn_on_root = 1
