# -*- coding: utf-8 -*-
"""Торговое королевство — UI на Kivy.
Экраны: город (здания + лог, у каждого здания кнопка постройки/улучшения)
и стройка (список возможных построек с ценами)."""
import os, sys, traceback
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
    from kivy.metrics import dp
    from kivy.uix.screenmanager import ScreenManager, Screen
    from kivy.core.window import Window
    from kivy.utils import platform as kivy_platform
    if kivy_platform == "android":
        Window.fullscreen = "auto"

    from game import GameState, BUILDINGS
except Exception:
    _crash_report(traceback.format_exc())
    raise

KV_SRC = r"""
#:import dp kivy.metrics.dp

<ResBar@BoxLayout>:
    text: ""
    canvas.before:
        Color:
            rgba: 0.12, 0.13, 0.18, 1
        Rectangle:
            pos: self.pos
            size: self.size
    Label:
        id: res_label
        text: root.text
        font_size: dp(15)
        color: 0.95, 0.92, 0.8, 1
        bold: True

<Card@BoxLayout>:
    orientation: "vertical"
    canvas.before:
        Color:
            rgba: 0.18, 0.20, 0.27, 1
        Rectangle:
            pos: self.pos
            size: self.size
    size_hint_y: None
    height: dp(72)
    padding: dp(10)
    spacing: dp(2)
    Label:
        id: title_label
        font_size: dp(16)
        bold: True
        color: 0.95, 0.92, 0.8, 1
        size_hint_y: None
        height: dp(20)
        text_size: self.width, None
        halign: "left"
    Label:
        id: info_label
        font_size: dp(13)
        color: 0.7, 0.72, 0.8, 1
        text_size: self.width, None
        halign: "left"

<BigButton@Button>:
    size_hint_y: None
    height: dp(52)
    font_size: dp(16)
    background_normal: ""
    background_color: 0.25, 0.45, 0.70, 1

ScreenManager:
    CityScreen:
    BuildScreen:

<CityScreen>:
    name: "city"
    BoxLayout:
        orientation: "vertical"
        padding: dp(8)
        spacing: dp(8)
        ResBar:
            id: resbar
            size_hint_y: None
            height: dp(44)
        Label:
            text: "ГОРОД"
            font_size: dp(18)
            bold: True
            color: 0.95, 0.92, 0.8, 1
            size_hint_y: None
            height: dp(28)
        ScrollView:
            GridLayout:
                id: buildings_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(6)
        ScrollView:
            size_hint_y: 0.35
            do_scroll_x: False
            GridLayout:
                id: log_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(2)
        BoxLayout:
            size_hint_y: None
            height: dp(52)
            spacing: dp(8)
            BigButton:
                text: "Строить"
                on_press: root.manager.current = "build"
            BigButton:
                text: "Дальше"
                background_color: 0.30, 0.55, 0.35, 1
                on_press: root.next_turn()

<BuildScreen>:
    name: "build"
    BoxLayout:
        orientation: "vertical"
        padding: dp(8)
        spacing: dp(8)
        Label:
            text: "СТРОЙКА"
            font_size: dp(18)
            bold: True
            color: 0.95, 0.92, 0.8, 1
            size_hint_y: None
            height: dp(28)
        ScrollView:
            GridLayout:
                id: options_grid
                cols: 1
                size_hint_y: None
                height: self.minimum_height
                spacing: dp(6)
        BigButton:
            text: "Назад в город"
            background_color: 0.45, 0.30, 0.20, 1
            on_press: root.manager.current = "city"
"""


class CityScreen(Screen):
    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        # Спецификация kivy.lang: во время разбора разметки ScreenManager
        # добавляет первый экран и диспатчит on_pre_enter ДО того,
        # как применятся правила и заполнятся ids. Пропускаем этот ранний
        # вызов: экран обновится из on_start и при следующих переключениях.
        if not self.ids:
            return
        s = App.get_running_app().state
        self.ids.resbar.text = s.status_line()

        grid = self.ids.buildings_grid
        grid.clear_widgets()
        if not s.buildings:
            grid.add_widget(self._make_card("Город пуст",
                                            "Постройте первое здание — начните с рынка"))
        for key, b in s.buildings.items():
            spec = BUILDINGS[key]
            if b["done_at"] > s.turn:
                info = f"Стройка: ещё {b['done_at'] - s.turn} ход(ов)"
            else:
                parts = []
                for res, amount in spec.get("income", {}).items():
                    icon = {"money": "мон.", "grain": "зерн."}.get(res, res)
                    parts.append(f"+{amount * b['level']} {icon}/ход")
                info = "  ".join(parts) or "Дохода нет"
                if spec.get("cap"):
                    info += f"  вместимость +{spec['cap']}"
            grid.add_widget(self._make_row(key, f"{spec['name']}  ур.{b['level']}", info))

        lg = self.ids.log_grid
        lg.clear_widgets()
        for line in reversed(s.log[-10:]):
            lg.add_widget(self._make_line(line))

    def _make_card(self, title, info):
        """Простая карточка без кнопки (для пустого города)."""
        from kivy.factory import Factory
        card = Factory.Card()
        card.ids["title_label"].text = title
        card.ids["info_label"].text = info
        return card

    def _make_row(self, key, title, info):
        """Карточка здания + кнопка постройки/улучшения рядом."""
        from kivy.factory import Factory
        from kivy.uix.boxlayout import BoxLayout
        from kivy.uix.button import Button

        s = App.get_running_app().state
        row = BoxLayout(orientation="horizontal", size_hint_y=None,
                        height=dp(72), spacing=dp(6))
        card = Factory.Card()
        card.ids["title_label"].text = title
        card.ids["info_label"].text = info
        row.add_widget(card)

        already = s.buildings.get(key, {"level": 0})["level"]
        btn = Button(text="Строить" if already == 0 else f"Ур.{already} → {already + 1}",
                     font_size=dp(13), size_hint_x=0.32,
                     background_normal="",
                     background_color=(0.25, 0.45, 0.70, 1))
        ok, _why = s.can_build(key)
        btn.disabled = not ok
        btn.bind(on_press=lambda inst, k=key: self.do_build(k))
        row.add_widget(btn)
        return row

    def _make_line(self, text):
        from kivy.uix.label import Label
        lab = Label(text=text, font_size=dp(12), color=(0.75, 0.75, 0.78, 1),
                    size_hint_y=None, height=dp(20), halign="left")
        lab.bind(size=lambda inst, w: setattr(inst, "text_size", (w[0], None)))
        return lab

    def do_build(self, key):
        App.get_running_app().state.build(key)
        self.refresh()

    def next_turn(self):
        App.get_running_app().state.process_turn()
        self.refresh()


class BuildScreen(Screen):
    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        if not self.ids:
            return
        s = App.get_running_app().state
        grid = self.ids.options_grid
        grid.clear_widgets()
        from kivy.factory import Factory
        from kivy.uix.button import Button
        from kivy.uix.boxlayout import BoxLayout
        for key, spec in BUILDINGS.items():
            cost = ", ".join(f"{v} {icon}" for res, v in spec["cost"].items()
                             for icon in [{"money": "мон.", "wood": "дер."}.get(res, res)])
            income = " ".join(f"+{v} {icon}/ход"
                              for r, v in spec.get("income", {}).items()
                              for icon in [{"money": "мон.", "grain": "зерн."}.get(r, r)])
            bt = spec["build_time"]
            rep_note = spec.get("rep", 0)
            rep_text = f" (+{rep_note} реп.)" if rep_note else ""
            info = f"Цена: {cost}   Доход: {income or '-'}   Стройка: {bt} х."
            card = Factory.Card()
            card.ids["title_label"].text = f"{spec['name']}{rep_text}"
            card.ids["info_label"].text = info

            row = BoxLayout(orientation="horizontal", size_hint_y=None,
                            height=dp(72), spacing=dp(6))
            row.add_widget(card)
            already = s.buildings.get(key, {"level": 0})["level"]
            btn = Button(text="Строить" if already == 0 else f"Ур.{already} -> {already+1}",
                         font_size=dp(12), size_hint_x=0.35,
                         background_normal="",
                         background_color=(0.25, 0.45, 0.70, 1))
            ok, why = s.can_build(key)
            btn.disabled = not ok
            btn.bind(on_press=lambda inst, k=key: self.do_build(k))
            row.add_widget(btn)
            grid.add_widget(row)

    def do_build(self, key):
        app = App.get_running_app()
        ok, why = app.state.build(key)
        if ok:
            self.refresh()
            self.manager.current = "city"


class KingdomApp(App):
    state = None

    def _save_path(self):
        try:
            return os.path.join(self.user_data_dir, "save.json")
        except Exception:
            return os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")

    def build(self):
        self.state = GameState.load(self._save_path())
        self.title = "Торговое королевство"
        return Builder.load_string(KV_SRC)

    def on_start(self):
        # ids к этому моменту полностью заполнены — обновляем первый экран.
        self.root.get_screen("city").refresh()

    def on_stop(self):
        try:
            self.state.save(self._save_path())
        except Exception:
            pass


if __name__ == "__main__":
    try:
        KingdomApp().run()
    except Exception:
        _crash_report(traceback.format_exc())
        raise
