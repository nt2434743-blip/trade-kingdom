
# -*- coding: utf-8 -*-
"""Торговое королевство — UI на Kivy.
Экраны: город (здания + лог) и стройка (что можно построить)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kivy.app import App
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.metrics import dp

from game import GameState, BUILDINGS

KV = Builder.load_string(r"""
#:import dp kivy.metrics.dp

<ResBar@BoxLayout>:
    canvas.before:
        Color:
            rgba: 0.12, 0.13, 0.18, 1
        Rectangle:
            pos: self.pos
            size: self.size
    Label:
        id: res_label
        text: ""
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
    title_label: title_label
    info_label: info_label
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
                text: "Дальше ▶"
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
            text: "◀ Назад в город"
            background_color: 0.45, 0.30, 0.20, 1
            on_press: root.manager.current = "city"
""")


class CityScreen(Screen):
    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        s = App.get_running_app().state
        self.ids.resbar.ids.res_label.text = s.status_line()

        grid = self.ids.buildings_grid
        grid.clear_widgets()
        if not s.buildings:
            card = self._make_card("Город пуст", "Постройте первое здание — начните с рынка")
            grid.add_widget(card)
        for key, b in s.buildings.items():
            spec = BUILDINGS[key]
            if b["done_at"] > s.turn:
                left = b["done_at"] - s.turn
                info = f"Стройка: ещё {left} ход(ов)"
            else:
                inc = ", ".join(f"+{v*n}{icon}" for res, v in spec.get("income", {}).items()
                                for n, icon in [((1, ""), )][:0]) or ""
                parts = []
                for res, amount in spec.get("income", {}).items():
                    icon = {"money": "💰", "grain": "🌾"}.get(res, "")
                    parts.append(f"+{amount * b['level']} {icon}/ход")
                info = "  ".join(parts) or "Дохода нет"
                if spec.get("cap"):
                    info += f"  вместимость +{spec['cap']}"
            card = self._make_card(f"{spec['name']}  ур.{b['level']}", info)
            grid.add_widget(card)

        lg = self.ids.log_grid
        lg.clear_widgets()
        for line in reversed(s.log[-10:]):
            lab = self._make_line(line)
            lg.add_widget(lab)

    def _make_card(self, title, info):
        from kivy.factory import Factory
        card = Factory.Card()
        card.title_label.text = title
        card.info_label.text = info
        return card

    def _make_line(self, text):
        from kivy.uix.label import Label
        lab = Label(text=text, font_size=dp(12), color=(0.75, 0.75, 0.78, 1),
                    size_hint_y=None, height=dp(20), halign="left")
        lab.bind(size=lambda inst, w: setattr(inst, "text_size", (w[0], None)))
        return lab

    def next_turn(self):
        App.get_running_app().state.process_turn()
        self.refresh()


class BuildScreen(Screen):
    def on_pre_enter(self, *args):
        s = App.get_running_app().state
        grid = self.ids.options_grid
        grid.clear_widgets()
        from kivy.factory import Factory
        from kivy.uix.button import Button
        from kivy.uix.boxlayout import BoxLayout
        for key, spec in BUILDINGS.items():
            cost = ", ".join(f"{v}{icon}" for res, v in spec["cost"].items()
                             for icon in [{"money": "💰", "wood": "🪵"}.get(res, res)])
            income = " ".join(f"+{v}{ {'money':'💰','grain':'🌾'}.get(r,r) }/ход"
                              for r, v in spec.get("income", {}).items())
            bt = spec["build_time"]
            info = f"Цена: {cost}   Доход: {income or '-'}   Стройка: {bt} х."
            card = Factory.Card()
            card.title_label.text = f"{spec['name']} ({spec.get('rep', 0) and '+' + str(spec.get('rep', 0)) + ' реп.' or ''})"
            card.info_label.text = info

            row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(72), spacing=dp(6))
            row.add_widget(card)
            already = s.buildings.get(key, {"level": 0})["level"]
            btn = Button(text="Строить" if already == 0 else f"Ур.{already} → {already+1}",
                         font_size=dp(12), size_hint_x=0.35,
                         background_normal="", background_color=(0.25, 0.45, 0.70, 1))
            ok, why = s.can_build(key)
            btn.disabled = not ok
            btn.bind(on_press=lambda inst, k=key: self.do_build(k))
            row.add_widget(btn)
            grid.add_widget(row)

    def do_build(self, key):
        app = App.get_running_app()
        ok, why = app.state.build(key)
        if ok:
            self.on_pre_enter()
            self.manager.current = "city"
            self.manager.get_screen("city").refresh()


class KingdomApp(App):
    title = "Торговое королевство"
    state = None

    def build(self):
        # Загружаем сохранение, если есть
        save_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")
        self.state = GameState.load(save_path)
        return KV

    def on_stop(self):
        self.state.save()


if __name__ == "__main__":
    KingdomApp().run()
