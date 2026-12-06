# -*- coding: utf-8 -*-
# Торговое королевство — UI на Kivy.
# Все экраны в едином стиле: вечернее небо, крепостная стена,
# скруглённые кнопки, полупрозрачные панели.
# Все здания видны сразу в две колонки БЕЗ прокрутки даже на 360x640 dp.
# Ходы проходят автоматически каждые 10 секунд; автосохранение в слот.
import os, sys, json, math, random, struct, wave, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ---------- Ловушка аварий: ошибка показывается на экране телефона ----------
def _crash_report(tb_text):
    saved = None
    for d in (os.environ.get("ANDROID_PRIVATE"), os.environ.get("ANDROID_APP_PATH"), os.getcwd()):
        if not d:
            continue
        try:
            saved = os.path.join(d, "crash_log.txt")
            with open(saved, "w", encoding="utf-8") as f:
                f.write(tb_text)
            break
        except Exception:
            saved = None
    try:
        from kivy.app import App
        from kivy.metrics import dp
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.scrollview import ScrollView
        from kivy.uix.label import Label

        class CrashApp(App):
            def build(self):
                box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))
                head = "Ошибка запуска игры"
                if saved:
                    head += " (записана в crash_log.txt)"
                box.add_widget(Label(text=head, size_hint_y=None, height=dp(34),
                                     font_size="13sp", color=(1, 0.85, 0.3, 1)))
                sv = ScrollView()
                box.add_widget(sv)
                lab = Label(text=tb_text, font_size="11sp", halign="left", valign="top",
                            size_hint_y=None, color=(1, 1, 1, 1))
                lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)),
                         texture_size=lambda inst, ts: setattr(inst, "height", ts[1]))
                sv.add_widget(lab)
                return box

        CrashApp(title="Ошибка").run()
    except Exception:
        pass


try:
    from kivy.app import App
    from kivy.lang import Builder
    from kivy.factory import Factory
    from kivy.metrics import dp
    from kivy.uix.screenmanager import ScreenManager, Screen
    from kivy.uix.button import Button
    from kivy.uix.widget import Widget
    from kivy.uix.label import Label
    from kivy.uix.boxlayout import BoxLayout
    from kivy.uix.gridlayout import GridLayout
    from kivy.core.audio import SoundLoader
    from kivy.core.window import Window
    from kivy.utils import platform as kivy_platform
    from kivy.clock import Clock
    from kivy.properties import ListProperty, NumericProperty
    if kivy_platform == "android":
        Window.fullscreen = "auto"

    from game import GameState, BUILDINGS
except Exception:
    _crash_report(traceback.format_exc())
    raise


# ---------- Синтез звука клика: короткий WAV без внешних файлов ----------
def _make_click_sound(path):
    rate = 44100
    dur = 0.06  # 60 мс — короткий «тик»
    n = int(rate * dur)
    frames = bytearray()
    for i in range(n):
        t = i / rate
        env = math.exp(-t * 60)  # быстрое затухание
        val = int(32767 * 0.5 * env * math.sin(2 * math.pi * 880 * t))
        frames += struct.pack("<h", val)
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(bytes(frames))


# ---------- Кнопки со звуком клика ----------
class SButton(Button):
    """Обычная кнопка, но при нажатии играет звук клика."""
    def on_press(self):
        app = App.get_running_app()
        if app is not None and hasattr(app, "play_click"):
            app.play_click()
        super().on_press()


class MenuButton(SButton):
    """Кнопка в стиле игры: скруглённая, с бликом,
    цвет задаётся свойством fill_color."""
    fill_color = ListProperty([0.22, 0.45, 0.68, 1])


Factory.register("SButton", SButton)
Factory.register("MenuButton", MenuButton)


# ---------- Ползунок громкости: своя отрисовка и свои касания ----------
class SoundSlider(Widget):
    """Ползунок звука в стиле игры: тёмная дорожка, зелёное заполнение,
    светлая круглая ручка. Зона касания шире самой дорожки — удобно пальцем."""
    value = NumericProperty(70)

    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(size=self._redraw, pos=self._redraw, value=self._redraw)

    def _redraw(self, *args):
        c = self.canvas
        c.clear()
        from kivy.graphics import Color, RoundedRectangle, Ellipse
        w, h = self.size
        if w < dp(20):
            return
        track_h = dp(10)
        cy = self.center_y
        with c:
            # Дорожка
            Color(0.13, 0.15, 0.22, 1)
            RoundedRectangle(pos=(self.x, cy - track_h / 2), size=(w, track_h),
                             radius=[track_h / 2])
            # Заполнение (до ручки)
            fill_w = w * self.value / 100.0
            if fill_w > 1:
                Color(0.35, 0.65, 0.45, 1)
                RoundedRectangle(pos=(self.x, cy - track_h / 2),
                                 size=(fill_w, track_h), radius=[track_h / 2])
            # Ручка
            Color(0.95, 0.92, 0.82, 1)
            r = dp(14)
            kx = self.x + w * self.value / 100.0
            Ellipse(pos=(kx - r, cy - r), size=(2 * r, 2 * r))

    def _set_from_touch(self, touch):
        if self.width <= 0:
            return False
        self.value = max(0, min(100, round((touch.x - self.x) / self.width * 100)))
        return True

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and abs(touch.y - self.center_y) <= dp(30):
            touch.grab(self)
            return self._set_from_touch(touch)
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            return self._set_from_touch(touch)
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            app = App.get_running_app()
            if app is not None:
                app._save_settings()
                app.play_click()  # подтверждение уровня звука на слух
            return True
        return super().on_touch_up(touch)


Factory.register("SoundSlider", SoundSlider)


# ---------- Декоративный фон (рисуется кодом, без картинок) ----------
class MenuBackground(Widget):
    """Вечернее небо с градиентом, звёзды, луна и силуэт крепостной стены."""
    def __init__(self, **kw):
        super().__init__(**kw)
        self.bind(size=self._redraw, pos=self._redraw)

    def _redraw(self, *args):
        c = self.canvas
        c.clear()
        from kivy.graphics import Color, Rectangle, Ellipse
        w, h = self.size
        if w < 2 or h < 2:
            return

        # Небо: плавный градиент из полос (синий вечер -> тёплый закат у земли)
        bands = 16
        top = (0.06, 0.08, 0.17)
        bottom = (0.42, 0.28, 0.26)
        for i in range(bands):
            t = i / (bands - 1)
            col = [top[j] + (bottom[j] - top[j]) * t for j in range(3)]
            with c:
                Color(col[0], col[1], col[2], 1)
                Rectangle(pos=(0, h * (1 - (i + 1) / bands)),
                          size=(w, h / bands + 1))

        # Звёзды: позиции фиксированы (заданы зерном), не мерцают от запуска к запуску
        rnd = random.Random(7)
        with c:
            Color(1, 1, 1, 0.65)
            for _ in range(50):
                x = rnd.uniform(0, w)
                y = rnd.uniform(h * 0.28, h * 0.95)
                r = rnd.uniform(0.8, 2.1)
                Ellipse(pos=(x - r, y - r), size=(2 * r, 2 * r))

        # Луна с мягким ореолом
        with c:
            Color(0.95, 0.93, 0.82, 0.10)
            r_glow = dp(46)
            Ellipse(pos=(w * 0.76 - r_glow, h * 0.80 - r_glow),
                    size=(2 * r_glow, 2 * r_glow))
            Color(0.95, 0.93, 0.82, 0.95)
            r_moon = dp(19)
            Ellipse(pos=(w * 0.76 - r_moon, h * 0.80 - r_moon),
                    size=(2 * r_moon, 2 * r_moon))

        # Силуэт крепостной стены с зубцами и двумя башнями с окнами
        dark = (0.085, 0.075, 0.11, 1)
        wall_h = dp(50)
        with c:
            Color(*dark)
            Rectangle(pos=(0, 0), size=(w, wall_h))
            x = 0.0
            while x < w:
                Rectangle(pos=(x, wall_h), size=(dp(12), dp(11)))
                x += dp(22)
            for fx in (0.13, 0.63):
                tx = w * fx
                Rectangle(pos=(tx, 0), size=(dp(40), dp(92)))
                mx = tx
                for _ in range(3):
                    Rectangle(pos=(mx, dp(92)), size=(dp(10), dp(10)))
                    mx += dp(15)
            # Тёплые окна башен
            Color(1, 0.72, 0.30, 0.55)
            for fx in (0.13, 0.63):
                wx = w * fx + dp(15)
                Rectangle(pos=(wx, dp(56)), size=(dp(9), dp(14)))
                Rectangle(pos=(wx, dp(28)), size=(dp(9), dp(14)))


# ---------- Переводы интерфейса ----------
STRINGS = {
    "ru": {
        "title": "ТОРГОВОЕ\nКОРОЛЕСТВО",
        "new_game": "Новая игра",
        "load": "Загрузить",
        "settings": "Настройки",
        "exit": "Выход",
        "back": "Назад",
        "new_game_header": "НОВАЯ ИГРА",
        "load_header": "ЗАГРУЗКА",
        "settings_header": "НАСТРОЙКИ",
        "language": "Язык",
        "sound": "Звук",
        "kingdom_name": "Название королевства",
        "slot_free": "Слот {n} — свободен",
        "slot_corrupt_new": "Слот {n} — файл повреждён (можно перезаписать)",
        "slot_busy": "Слот {n} — занят: {name}, ход {turn} (перезапишет)",
        "slot_empty": "Слот {n} — пустой",
        "slot_corrupt": "Слот {n} — файл повреждён",
        "slot_load": "Слот {n}: {name} — ход {turn}",
        "in_menu": "В меню",
        "price": "Цена: {c}",
        "gives": "Даёт: {i}",
        "capacity": "вместим. +{c}",
        "build_time": "стройка {t} х.",
        "build": "Строить",
        "upgrade": "Улучшить → {n}",
        "building": "Стройка идёт",
        "under_construction": "Стройка: ещё {t} ход(ов)",
        "upgr_cost": "Улучшение: {c}",
        "no_income": "Дохода нет",
        "u_m": "мон.", "u_w": "дер.", "u_g": "зерн.",
        "per_turn": "/ход",
        "lvl": "ур.",
        "timer": "ход {t} · след. через {s} с",
        "unnamed": "Королевство без имени",
        "money": "Деньги", "grain_res": "Зерно", "wood_res": "Дерево", "people": "Люди",
        "rep_0": "Безвестный", "rep_5": "Скромный", "rep_15": "Известный",
        "rep_30": "Уважаемый", "rep_60": "Легендарный",
        "delta_prefix": "За ход:",
        "delta_none": "изменений нет",
        "rep_short": "реп.",
    },
    "en": {
        "title": "TRADE\nKINGDOM",
        "new_game": "New game",
        "load": "Load game",
        "settings": "Settings",
        "exit": "Exit",
        "back": "Back",
        "new_game_header": "NEW GAME",
        "load_header": "LOAD GAME",
        "settings_header": "SETTINGS",
        "language": "Language",
        "sound": "Sound",
        "kingdom_name": "Kingdom name",
        "slot_free": "Slot {n} — free",
        "slot_corrupt_new": "Slot {n} — corrupt file (may overwrite)",
        "slot_busy": "Slot {n} — used: {name}, turn {turn} (will be overwritten)",
        "slot_empty": "Slot {n} — empty",
        "slot_corrupt": "Slot {n} — corrupt file",
        "slot_load": "Slot {n}: {name} — turn {turn}",
        "in_menu": "Menu",
        "price": "Price: {c}",
        "gives": "Gives: {i}",
        "capacity": "capacity +{c}",
        "build_time": "build {t} t.",
        "build": "Build",
        "upgrade": "Upgrade → {n}",
        "building": "Under construction",
        "under_construction": "Building: {t} more turn(s)",
        "upgr_cost": "Upgrade: {c}",
        "no_income": "No income",
        "u_m": "coins", "u_w": "wood", "u_g": "grain",
        "per_turn": "/turn",
        "lvl": "lv.",
        "timer": "turn {t} · next in {s} s",
        "unnamed": "Unnamed kingdom",
        "money": "Money", "grain_res": "Grain", "wood_res": "Wood", "people": "People",
        "rep_0": "Unknown", "rep_5": "Modest", "rep_15": "Well-known",
        "rep_30": "Respected", "rep_60": "Legendary",
        "delta_prefix": "Per turn:",
        "delta_none": "no changes",
        "rep_short": "rep.",
    },
}

BUILDING_NAMES_EN = {
    "market": "Market", "mill": "Mill", "forge": "Forge", "tavern": "Tavern",
    "granary": "Granary", "harbor": "Harbor", "lumbermill": "Lumber mill",
}


def tr(key, **kw):
    app = App.get_running_app()
    lang = getattr(app, "lang", "ru") if app is not None else "ru"
    text = STRINGS.get(lang, STRINGS["ru"]).get(key) or STRINGS["ru"].get(key) or key
    return text.format(**kw) if kw else text


def unit(res):
    return {"money": tr("u_m"), "wood": tr("u_w"), "grain": tr("u_g")}.get(res, res)


def bname(key, spec):
    app = App.get_running_app()
    if app is not None and getattr(app, "lang", "ru") == "en":
        return BUILDING_NAMES_EN.get(key, spec["name"])
    return spec["name"]


def rep_title(rep):
    if rep >= 60:
        return tr("rep_60")
    if rep >= 30:
        return tr("rep_30")
    if rep >= 15:
        return tr("rep_15")
    if rep >= 5:
        return tr("rep_5")
    return tr("rep_0")


KV_SRC = r"""
#:import dp kivy.metrics.dp

<ResBar@BoxLayout>:
    text: ""
    size_hint_y: None
    height: dp(40)
    padding: [dp(14), dp(2)]
    canvas.before:
        Color:
            rgba: 0.10, 0.11, 0.17, 0.85
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12)]
    Label:
        id: res_label
        text: root.text
        font_size: dp(14)
        color: 0.95, 0.92, 0.8, 1
        bold: True

<BuildingCard@BoxLayout>:
    orientation: "vertical"
    size_hint_y: None
    height: dp(102)
    padding: [dp(8), dp(6)]
    spacing: dp(3)
    canvas.before:
        Color:
            rgba: 0.10, 0.11, 0.17, 0.85
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(10)]
    Label:
        id: title_label
        font_size: dp(14)
        bold: True
        color: 1, 0.84, 0.42, 1
        size_hint_y: None
        height: dp(18)
        text_size: self.width, None
        halign: "left"
    Label:
        id: info_label
        font_size: dp(11)
        color: 0.8, 0.82, 0.88, 1
        size_hint_y: None
        height: dp(28)
        text_size: self.width, None
        halign: "left"
        valign: "top"
    MenuButton:
        id: action_btn
        size_hint_y: None
        height: dp(34)
        font_size: dp(12)
        fill_color: 0.22, 0.45, 0.68, 1

<BigButton@SButton>:
    size_hint_y: None
    height: dp(52)
    font_size: dp(16)
    background_normal: ""
    background_color: 0.25, 0.45, 0.70, 1

<MenuButton>:
    background_normal: ""
    background_down: ""
    background_color: 0, 0, 0, 0
    size_hint_y: None
    height: dp(48)
    font_size: dp(15)
    canvas.before:
        Color:
            rgba: (0.34, 0.34, 0.37, 1) if root.disabled else root.fill_color
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(10)]
        Color:
            rgba: 1, 1, 1, 0.10
        RoundedRectangle:
            pos: self.x + dp(6), self.y + self.height * 0.52
            size: self.width - dp(12), self.height * 0.44 - dp(4)
            radius: [dp(7)]

<StyledInput@TextInput>:
    background_normal: ""
    background_active: ""
    size_hint_y: None
    height: dp(48)
    font_size: dp(15)
    foreground_color: 0.95, 0.92, 0.8, 1
    cursor_color: 0.95, 0.78, 0.35, 1
    hint_text_color: 0.55, 0.57, 0.66, 1
    padding: [dp(12), dp(12), dp(12), dp(10)]
    canvas.before:
        Color:
            rgba: 0.10, 0.12, 0.19, 0.95
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12)]
        Color:
            rgba: 0.32, 0.33, 0.45, 1
        Line:
            rounded_rectangle: (self.x, self.y, self.width, self.height, dp(12))
            width: dp(1)

ScreenManager:
    MenuScreen:
    SlotsScreen:
    SettingsScreen:
    CityScreen:

<MenuScreen>:
    name: "menu"
    FloatLayout:
        MenuBackground:
        Label:
            id: menu_title
            text: "ТОРГОВОЕ\nКОРОЛЕСТВО"
            font_size: dp(34)
            bold: True
            color: 1, 0.84, 0.42, 1
            size_hint: None, None
            size: dp(320), dp(96)
            pos_hint: {"center_x": 0.5, "center_y": 0.80}
        BoxLayout:
            orientation: "vertical"
            size_hint: None, None
            width: dp(250)
            height: dp(184)
            spacing: dp(12)
            pos_hint: {"center_x": 0.5, "center_y": 0.52}
            MenuButton:
                id: btn_new
                height: dp(58)
                font_size: dp(18)
                fill_color: 0.22, 0.45, 0.68, 1
                text: "Новая игра"
                on_press: app.open_slots("new")
            MenuButton:
                id: btn_load
                fill_color: 0.30, 0.50, 0.42, 1
                text: "Загрузить"
                on_press: app.open_slots("load")
            MenuButton:
                id: btn_settings
                fill_color: 0.36, 0.34, 0.50, 1
                text: "Настройки"
                on_press: root.manager.current = "settings"
        MenuButton:
            id: btn_exit
            size_hint: None, None
            width: dp(160)
            height: dp(40)
            font_size: dp(13)
            pos_hint: {"center_x": 0.5, "y": 0.13}
            fill_color: 0.48, 0.21, 0.19, 1
            text: "Выход"
            on_press: app.exit_game()

<SlotsScreen>:
    name: "slots"
    FloatLayout:
        MenuBackground:
        BoxLayout:
            orientation: "vertical"
            padding: dp(16)
            spacing: dp(10)
            Label:
                id: slots_title
                text: "НОВАЯ ИГРА"
                font_size: dp(22)
                bold: True
                color: 1, 0.84, 0.42, 1
                size_hint_y: None
                height: dp(34)
            StyledInput:
                id: name_input
                multiline: False
                write_tab: False
            # Слоты: обычный контейнер без прокрутки — их всего три
            BoxLayout:
                orientation: "vertical"
                spacing: dp(10)
                size_hint_y: 1
                BoxLayout:
                    id: slot_box
                    orientation: "vertical"
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(10)
                Widget:
            # Назад — узкая кнопка внизу по центру, как "Выход" в меню
            AnchorLayout:
                anchor_x: "center"
                anchor_y: "bottom"
                size_hint_y: None
                height: dp(60)
                MenuButton:
                    id: slots_back
                    size_hint: None, None
                    width: dp(160)
                    height: dp(42)
                    font_size: dp(13)
                    fill_color: 0.45, 0.30, 0.20, 1
                    text: "Назад"
                    on_press: root.manager.current = "menu"

<SettingsScreen>:
    name: "settings"
    FloatLayout:
        MenuBackground:
        BoxLayout:
            orientation: "vertical"
            padding: dp(16)
            spacing: dp(10)
            Label:
                id: settings_title
                text: "НАСТРОЙКИ"
                font_size: dp(22)
                bold: True
                color: 1, 0.84, 0.42, 1
                size_hint_y: None
                height: dp(34)
            # Полупрозрачная тёмная панель с пунктами настроек
            BoxLayout:
                orientation: "vertical"
                size_hint_y: 1
                padding: dp(14)
                canvas.before:
                    Color:
                        rgba: 0.10, 0.11, 0.17, 0.72
                    RoundedRectangle:
                        pos: self.pos
                        size: self.size
                        radius: [dp(14)]
                GridLayout:
                    id: settings_grid
                    cols: 1
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(8)
                Widget:
            AnchorLayout:
                anchor_x: "center"
                anchor_y: "bottom"
                size_hint_y: None
                height: dp(60)
                MenuButton:
                    id: settings_back
                    size_hint: None, None
                    width: dp(160)
                    height: dp(42)
                    font_size: dp(13)
                    fill_color: 0.45, 0.30, 0.20, 1
                    text: "Назад"
                    on_press: root.manager.current = "menu"

<CityScreen>:
    name: "city"
    FloatLayout:
        MenuBackground:
        BoxLayout:
            orientation: "vertical"
            padding: dp(8)
            spacing: dp(6)
            ResBar:
                id: resbar
            Label:
                id: delta_label
                text: ""
                font_size: dp(12)
                color: 0.62, 0.85, 0.55, 1
                size_hint_y: None
                height: dp(18)
            BoxLayout:
                size_hint_y: None
                height: dp(26)
                spacing: dp(8)
                Label:
                    id: city_title
                    text: "ГОРОД"
                    font_size: dp(16)
                    bold: True
                    color: 1, 0.84, 0.42, 1
                Label:
                    id: timer_label
                    text: ""
                    font_size: dp(11)
                    color: 0.8, 0.82, 0.7, 1
            ScrollView:
                do_scroll_x: False
                GridLayout:
                    id: buildings_grid
                    cols: 2
                    size_hint_y: None
                    height: self.minimum_height
                    spacing: dp(6)
            # Лог на тёмной полупрозрачной панели + кнопка "В меню"
            BoxLayout:
                size_hint_y: None
                height: dp(80)
                spacing: dp(6)
                BoxLayout:
                    orientation: "vertical"
                    padding: [dp(10), dp(4)]
                    canvas.before:
                        Color:
                            rgba: 0.10, 0.11, 0.17, 0.72
                        RoundedRectangle:
                            pos: self.pos
                            size: self.size
                            radius: [dp(12)]
                    ScrollView:
                        do_scroll_x: False
                        GridLayout:
                            id: log_grid
                            cols: 1
                            size_hint_y: None
                            height: self.minimum_height
                            spacing: dp(1)
                AnchorLayout:
                    anchor_x: "right"
                    anchor_y: "bottom"
                    size_hint_x: None
                    width: dp(150)
                    MenuButton:
                        id: menu_btn
                        size_hint: None, None
                        width: dp(140)
                        height: dp(42)
                        font_size: dp(13)
                        fill_color: 0.45, 0.30, 0.20, 1
                        text: "В меню"
                        on_press: app.go_to_menu()
"""


class MenuScreen(Screen):
    def on_pre_enter(self, *args):
        App.get_running_app()._apply_static_texts()


class SlotsScreen(Screen):
    def on_pre_enter(self, *args):
        App.get_running_app().refresh_slots()


class SettingsScreen(Screen):
    def on_pre_enter(self, *args):
        App.get_running_app().refresh_settings()


class CityScreen(Screen):
    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        if not self.ids:
            return
        s = App.get_running_app().state
        if s is None:
            return
        self.ids.resbar.text = self._status_text(s)
        self.ids.delta_label.text = self._delta_text(s)
        self.ids.city_title.text = s.save_name
        self.ids.menu_btn.text = tr("in_menu")

        grid = self.ids.buildings_grid
        grid.clear_widgets()
        for key, spec in BUILDINGS.items():
            grid.add_widget(self._make_card(key, spec))

        lg = self.ids.log_grid
        lg.clear_widgets()
        for line in reversed(s.log[-4:]):
            lg.add_widget(self._make_line(line))

    def _status_text(self, s):
        """Строка ресурсов, переведённая на текущий язык интерфейса."""
        return (f"{tr('money')}: {s.money}  {tr('grain_res')}: {s.grain}  "
                f"{tr('wood_res')}: {s.wood}  {tr('people')}: {s.pop}/{s.capacity()}  "
                f"{rep_title(s.rep)}")

    def _cost_text(self, spec):
        return ", ".join(f"{v} {unit(res)}" for res, v in spec["cost"].items())

    def _income_text(self, spec):
        return " ".join(f"+{v} {unit(r)}{tr('per_turn')}"
                        for r, v in spec.get("income", {}).items())

    def _delta_text(self, s):
        """Чистый прирост ресурсов за следующий ход (без случайных событий)."""
        totals = {}
        rep = 0
        for key, b in s.buildings.items():
            if b["done_at"] > s.turn:
                continue
            for res, amount in BUILDINGS[key].get("income", {}).items():
                totals[res] = totals.get(res, 0) + amount * b["level"]
            rep += BUILDINGS[key].get("rep", 0) * b["level"]
        totals["grain"] = totals.get("grain", 0) - s.pop // 2  # люди едят всегда
        parts = [f"{v:+d} {unit(r)}" for r, v in totals.items() if v]
        if rep:
            parts.append(f"+{rep} {tr('rep_short')}")
        return (tr("delta_prefix") + " "
                + ("  ".join(parts) if parts else tr("delta_none")))

    def _make_card(self, key, spec):
        """Карточка здания: название, ровно 2 строки инфо, кнопка действия.
        Две строки — требование компоновки: карточка 102 dp, место ограничено,
        поэтому цена+срок стройки и доход+вместимость сжаты в одну строку."""
        s = App.get_running_app().state
        b = s.buildings.get(key)
        level = b["level"] if b else 0

        if level == 0:
            title = bname(key, spec)
            line1 = tr("price", c=self._cost_text(spec))
            if spec["build_time"]:
                line1 += " · " + tr("build_time", t=spec["build_time"])
            line2 = self._income_text(spec) or tr("no_income")
            if spec.get("cap"):
                line2 += " · " + tr("capacity", c=spec["cap"])
            info = line1 + "\n" + line2
            btn_text = tr("build")
        elif b["done_at"] > s.turn:
            title = f"{bname(key, spec)}  {tr('lvl')}{level}"
            info = tr("under_construction", t=b["done_at"] - s.turn)
            btn_text = tr("building")
        else:
            title = f"{bname(key, spec)}  {tr('lvl')}{level}"
            line1 = self._income_text(spec) or tr("no_income")
            if spec.get("cap"):
                line1 += " · " + tr("capacity", c=spec["cap"])
            cost = self._cost_text(spec)
            info = line1 + ("\n" + tr("upgr_cost", c=cost) if cost else "")
            btn_text = tr("upgrade", n=level + 1)

        card = Factory.BuildingCard()
        card.ids["title_label"].text = title
        card.ids["info_label"].text = info
        btn = card.ids["action_btn"]
        btn.text = btn_text
        ok, _why = s.can_build(key)
        if b is not None and b["done_at"] > s.turn:
            ok = False  # во время стройки кнопка неактивна
        btn.disabled = not ok
        btn.bind(on_press=lambda inst, k=key: self.do_build(k))
        return card

    def _make_line(self, text):
        lab = Label(text=text, font_size=dp(11), color=(0.8, 0.8, 0.84, 1),
                    size_hint_y=None, height=dp(17), halign="left")
        lab.bind(size=lambda inst, w: setattr(inst, "text_size", (w[0], None)))
        return lab

    def do_build(self, key):
        app = App.get_running_app()
        app.state.build(key)
        app.save_game()
        self.refresh()


class KingdomApp(App):
    state = None
    current_slot = None
    slots_mode = "new"
    TURN_SECONDS = 10

    # ---------- пути и слоты ----------
    def _data_dir(self):
        try:
            return self.user_data_dir
        except Exception:
            return os.path.dirname(os.path.abspath(__file__))

    def _slot_path(self, n):
        return os.path.join(self._data_dir(), f"slot_{n}.json")

    def _slot_info(self, n):
        """dict — данные слота; 'corrupt' — файл повреждён; None — слот пуст."""
        path = self._slot_path(n)
        if not os.path.exists(path):
            return None
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or "turn" not in data:
                return "corrupt"
            return data
        except Exception:
            return "corrupt"

    def save_game(self):
        if self.state is None or self.current_slot is None:
            return
        try:
            self.state.save(self._slot_path(self.current_slot))
        except Exception:
            pass

    # ---------- настройки ----------
    def _settings_path(self):
        return os.path.join(self._data_dir(), "settings.json")

    def _load_settings(self):
        self.lang = "ru"
        self.volume = 70
        try:
            with open(self._settings_path(), encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if data.get("lang") in STRINGS:
                    self.lang = data["lang"]
                v = data.get("volume")
                if isinstance(v, (int, float)):
                    self.volume = max(0, min(100, int(v)))
        except Exception:
            pass

    def _save_settings(self):
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump({"lang": self.lang, "volume": self.volume}, f,
                          ensure_ascii=False)
        except Exception:
            pass

    def _init_sound(self):
        self.click_sound = None
        try:
            path = os.path.join(self._data_dir(), "click.wav")
            if not os.path.exists(path):
                _make_click_sound(path)
            self.click_sound = SoundLoader.load(path)
        except Exception:
            self.click_sound = None

    def play_click(self):
        if self.volume <= 0:
            return
        snd = getattr(self, "click_sound", None)
        if snd:
            try:
                snd.volume = self.volume / 100.0
                snd.play()
            except Exception:
                pass

    def refresh_settings(self):
        scr = self.root.get_screen("settings")
        scr.ids.settings_title.text = tr("settings_header")
        scr.ids.settings_back.text = tr("back")
        grid = scr.ids.settings_grid
        grid.clear_widgets()

        def row_label(text):
            lab = Label(text=text, font_size=dp(15), color=(0.95, 0.92, 0.8, 1),
                        size_hint_y=None, height=dp(30), halign="left")
            lab.bind(size=lambda inst, sz: setattr(inst, "text_size", (sz[0], None)))
            return lab

        # Язык
        grid.add_widget(row_label(tr("language")))
        lang_btn = Factory.MenuButton()
        lang_btn.text = "Русский" if self.lang == "ru" else "English"
        lang_btn.height = dp(52)
        lang_btn.fill_color = (0.22, 0.45, 0.68, 1)
        lang_btn.bind(on_press=lambda inst: self.cycle_language())
        grid.add_widget(lang_btn)

        # Звук: свой ползунок — дорожка, заполнение, ручка
        self._sound_label = row_label(f"{tr('sound')}: {self.volume}%")
        grid.add_widget(self._sound_label)
        sl = Factory.SoundSlider()
        sl.size_hint_y = None
        sl.height = dp(56)
        sl.value = self.volume
        sl.bind(value=lambda inst, val: self._live_volume(val))
        grid.add_widget(sl)

    def _live_volume(self, val):
        self.volume = max(0, min(100, int(val)))
        lab = getattr(self, "_sound_label", None)
        if lab is not None:
            lab.text = f"{tr('sound')}: {self.volume}%"

    def cycle_language(self):
        self.lang = "en" if self.lang == "ru" else "ru"
        self._save_settings()
        self._apply_static_texts()
        self.refresh_settings()

    def _apply_static_texts(self):
        """Переводит надписи, зашитые в разметке меню и слотов."""
        try:
            menu = self.root.get_screen("menu")
            menu.ids.menu_title.text = tr("title")
            menu.ids.btn_new.text = tr("new_game")
            menu.ids.btn_load.text = tr("load")
            menu.ids.btn_settings.text = tr("settings")
            menu.ids.btn_exit.text = tr("exit")
            slots = self.root.get_screen("slots")
            slots.ids.slots_title.text = (tr("new_game_header")
                                          if self.slots_mode == "new"
                                          else tr("load_header"))
            slots.ids.name_input.hint_text = tr("kingdom_name")
            slots.ids.slots_back.text = tr("back")
        except Exception:
            pass

    # ---------- навигация ----------
    def open_slots(self, mode):
        self.slots_mode = mode
        self.root.current = "slots"

    def refresh_slots(self):
        scr = self.root.get_screen("slots")
        scr.ids.slots_title.text = tr("new_game_header" if self.slots_mode == "new"
                                      else "load_header")
        # Поле имени видно только в режиме новой игры
        scr.ids.name_input.height = dp(48) if self.slots_mode == "new" else dp(0)
        scr.ids.name_input.disabled = self.slots_mode != "new"

        box = scr.ids.slot_box
        box.clear_widgets()
        for n in (1, 2, 3):
            info = self._slot_info(n)
            if self.slots_mode == "new":
                if info is None:
                    label = tr("slot_free", n=n)
                    fill = (0.30, 0.55, 0.35, 1)
                    enabled = True
                elif info == "corrupt":
                    label = tr("slot_corrupt_new", n=n)
                    fill = (0.30, 0.55, 0.35, 1)
                    enabled = True
                else:
                    label = tr("slot_busy", n=n, name=info.get("save_name", "?"),
                               turn=info.get("turn", "?"))
                    fill = (0.30, 0.55, 0.35, 1)
                    enabled = True
            else:
                if info is None:
                    label = tr("slot_empty", n=n)
                    fill = (0.34, 0.34, 0.37, 1)
                    enabled = False
                elif info == "corrupt":
                    label = tr("slot_corrupt", n=n)
                    fill = (0.34, 0.34, 0.37, 1)
                    enabled = False
                else:
                    label = tr("slot_load", n=n, name=info.get("save_name", "?"),
                               turn=info.get("turn", "?"))
                    fill = (0.22, 0.45, 0.68, 1)
                    enabled = True
            btn = Factory.MenuButton()
            btn.text = label
            btn.fill_color = fill
            btn.disabled = not enabled
            btn.font_size = dp(14)
            btn.bind(on_press=lambda inst, k=n: self.on_slot_pressed(k))
            box.add_widget(btn)

    def on_slot_pressed(self, n):
        if self.slots_mode == "new":
            name = self.root.get_screen("slots").ids.name_input.text.strip()
            if not name:
                name = tr("unnamed")
            self.state = GameState()
            self.state.save_name = name
            self.current_slot = n
            self.save_game()
        else:
            info = self._slot_info(n)
            if info is None or info == "corrupt":
                return
            self.state = GameState.load(self._slot_path(n))
            self.current_slot = n
        self.secs_left = self.TURN_SECONDS
        self.root.current = "city"
        self.root.get_screen("city").refresh()

    def go_to_menu(self):
        self.save_game()
        self.state = None
        self.current_slot = None
        self.root.current = "menu"

    def exit_game(self):
        self.save_game()
        self.stop()

    # ---------- жизненный цикл ----------
    def build(self):
        self.title = "Торговое королевство"
        self._load_settings()
        self._init_sound()
        self.secs_left = self.TURN_SECONDS
        return Builder.load_string(KV_SRC)

    def on_start(self):
        self._apply_static_texts()
        Clock.schedule_interval(self._tick, 1)

    def _tick(self, dt):
        # Ходы идут только в городе; в меню и на выборе слота время стоит.
        if self.state is None or self.root.current != "city":
            return
        if self.secs_left > 1:
            self.secs_left -= 1
        else:
            self.secs_left = self.TURN_SECONDS
            self.state.process_turn()
            self.save_game()  # автосохранение после каждого хода
        self._update_timer_label()
        self.root.get_screen("city").refresh()

    def _update_timer_label(self):
        try:
            scr = self.root.get_screen("city")
            if self.state is not None:
                scr.ids.timer_label.text = tr("timer", t=self.state.turn,
                                              s=self.secs_left)
        except Exception:
            pass

    def on_stop(self):
        self.save_game()


if __name__ == "__main__":
    try:
        KingdomApp().run()
    except Exception:
        _crash_report(traceback.format_exc())
        raise
