
# Торговое королевство (Python + Kivy)

Текстовая экономическая стратегия. Движок — чистый Python без зависимостей,
интерфейс — Kivy. Всё собирается в APK через Buildozer.

## Структура
- `game.py`     — движок: ресурсы, здания, события, сохранение. Без графики.
- `main.py`     — Kivy-интерфейс: экран города, экран стройки, лог событий.
- `buildozer.spec` — настройки сборки APK.

## Запуск на компьютере (для отладки баланса)
    pip install kivy
    python main.py

## Сборка APK (только Linux/WSL2/Docker!)
    # 1. Окружение (Ubuntu/WSL2):
    sudo apt update && sudo apt install -y git zip unzip openjdk-17-jdk \
         python3-pip autoconf libtool pkg-config zlib1g-dev libncurses5-dev \
         libncurses5 libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev
    pip install buildozer cython==0.29.36

    # 2. В папке проекта:
    buildozer init          # если spec нет (он уже есть)
    buildozer -v android debug   # первая сборка 30–60 минут

    # 3. APK появится в bin/, ставится на телефон напрямую или:
    buildozer android deploy run logcat

## Публикация
- RuStore: APK напрямую, бесплатно, модерация до 72 ч.
- Google Play: нужен AAB (buildozer android release + bundletool), $25, закрытый
  тест 12 тестеров x 14 дней для новых аккаунтов.

## Что дальше улучшать
1. Баланс чисел (наши тестовые прогоны показали: экономика выходит на равновесие,
   голод наказывает заметно, но не убивает мгновенно).
2. Покупка ресурсов (кнопка "Торговать" — пока не реализована).
3. Иконки, шрифт, сплэш-экран.
