# -*- coding: utf-8 -*-
"""Торговое королевство — игровой движок.
Чистый Python: без Kivy, без библиотек. Один и тот же файл
работает на ПК и внутри APK."""
import json, random
from dataclasses import dataclass, field, fields

# ---------- Каталог зданий ----------
BUILDINGS = {
    "market":  {"name": "Рынок",     "cost": {"money": 120, "wood": 10},
                "income": {"money": 15}, "rep": 1,  "build_time": 0},
    "mill":    {"name": "Мельница",  "cost": {"money": 90, "wood": 25},
                "income": {"grain": 20}, "build_time": 0},
    "forge":   {"name": "Кузница",   "cost": {"money": 180, "wood": 40},
                "income": {"money": 34}, "rep": 1, "build_time": 1},
    "tavern":  {"name": "Таверна",   "cost": {"money": 110, "wood": 30},
                "income": {"money": 6}, "rep": 3, "build_time": 0},
    "granary": {"name": "Амбар",     "cost": {"money": 140, "wood": 50},
                "cap": 30, "build_time": 1},
    "harbor":  {"name": "Порт",      "cost": {"money": 320, "wood": 90},
                "income": {"money": 65}, "rep": 4, "build_time": 3},
    "lumbermill": {
        "name": "Лесопилка",
        "cost": {"money": 40, "grain": 10},
        "income": {"wood": 5},
        "build_time": 2,
        "rep": 1,
    },
}

EVENTS = [
    ("good", "Урожайный год: +30 зерна"),
    ("good", "Караван привёз подарки: +60 монет"),
    ("bad",  "Засуха: -40 зерна"),
    ("bad",  "Крысы в амбаре: -25 зерна"),
    ("bad",  "Ремонт моста: казна -50 монет"),
    ("neutral", "Гильдия купцов просит снизить цену на зерно"),
]

REP_TITLES = [(60, "Легендарный"), (30, "Уважаемый"), (15, "Известный"),
              (5, "Скромный"), (0, "Безвестный")]


@dataclass
class GameState:
    turn: int = 1
    year: int = 1200
    money: int = 200
    grain: int = 120
    wood: int = 60
    pop: int = 24
    rep: int = 0
    buildings: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    save_name: str = "Без названия"

    # ---------- служебное ----------
    def title(self):
        for threshold, name in REP_TITLES:
            if self.rep >= threshold:
                return name
        return "Безвестный"

    def capacity(self):
        base = 60
        for key, b in self.buildings.items():
            if b["done_at"] <= self.turn:
                base += BUILDINGS[key].get("cap", 0) * b["level"]
        return base

    def say(self, icon, text):
        self.log.append(f"{icon} Ход {self.turn}: {text}")
        self.log = self.log[-30:]

    # ---------- проверки ----------
    def can_build(self, key):
        if key not in BUILDINGS:
            return False, "Нет такого здания"
        cost = BUILDINGS[key]["cost"]
        for res, amount in cost.items():
            if getattr(self, res) < amount:
                return False, f"Не хватает {res}"
        return True, ""

    def build(self, key):
        ok, why = self.can_build(key)
        if not ok:
            return False, why
        spec = BUILDINGS[key]
        for res, amount in spec["cost"].items():
            setattr(self, res, getattr(self, res) - amount)
        entry = self.buildings.setdefault(key, {"level": 0, "done_at": self.turn})
        entry["level"] += 1
        entry["done_at"] = self.turn + spec["build_time"]
        self.say(">", f"Начато: {spec['name']}")
        return True, "Стройка начата"

    # ---------- главный цикл хода ----------
    def process_turn(self):
        rep_gain = 0
        # 1. Доходы и содержание (только достроенные)
        for key, b in self.buildings.items():
            if b["done_at"] > self.turn:
                continue
            spec = BUILDINGS[key]
            for res, amount in spec.get("income", {}).items():
                setattr(self, res, getattr(self, res) + amount * b["level"])
            rep_gain += spec.get("rep", 0) * b["level"]
            for res, amount in spec.get("upkeep", {}).items():
                setattr(self, res, getattr(self, res) - amount * b["level"])
        self.rep += rep_gain

        # 2. Население ест зерно и растёт
        food_needed = self.pop // 2
        if self.grain >= food_needed:
            self.grain -= food_needed
            if self.grain > 0 and self.pop < self.capacity():
                grown = max(1, (self.grain + self.money) // 150)
                self.pop = min(self.pop + grown, self.capacity())
        else:
            self.grain = 0  # голод: съедается всё до последнего зерна
            lost = max(1, self.pop // 20)
            self.pop = max(1, self.pop - lost)
            self.rep = max(0, self.rep - 1)
            self.say("!", "Голод! Население убывает, репутация падает")

        # 3. Событие с шансом 35%
        if random.random() < 0.35:
            kind, text = random.choice(EVENTS)
            if "зерна" in text and kind == "good":
                self.grain += 30
            elif "монет" in text and kind == "good":
                self.money += 60
            elif "Засуха" in text:
                self.grain = max(0, self.grain - 40)
            elif "Крысы" in text:
                self.grain = max(0, self.grain - 25)
            elif "моста" in text:
                self.money = max(0, self.money - 50)
            icon = {"good": "+", "bad": "!", "neutral": "~"}[kind]
            self.say(icon, text)

        # 4. Границы
        self.money = max(0, self.money)
        self.turn += 1
        if self.turn % 12 == 0:
            self.year += 1

    # ---------- сохранение ----------
    def save(self, path="save.json"):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.__dict__, f, ensure_ascii=False)

    @classmethod
    def load(cls, path="save.json"):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            known = {f.name for f in fields(cls)}
            state = cls(**{k: v for k, v in data.items() if k in known})
            state.buildings = {k: dict(v) for k, v in state.buildings.items()}
            state.log = list(state.log)
            return state
        except Exception:
            return cls()

    def status_line(self):
        return (f"Деньги:{self.money}  Зерно:{self.grain}  Дерево:{self.wood}  "
                f"Люди:{self.pop}/{self.capacity()}  {self.title()}")

    def delta_line(self):
        """Прогноз изменения ресурсов за следующий ход (без случайных событий)."""
        money = grain = wood = rep = 0
        for key, b in self.buildings.items():
            if b["done_at"] > self.turn:
                continue
            spec = BUILDINGS[key]
            for res, amount in spec.get("income", {}).items():
                if res == "money":
                    money += amount * b["level"]
                elif res == "grain":
                    grain += amount * b["level"]
                elif res == "wood":
                    wood += amount * b["level"]
            rep += spec.get("rep", 0) * b["level"]
        grain -= self.pop // 2  # население ест всегда
        parts = []
        if money:
            parts.append(f"{money:+d} мон.")
        if grain:
            parts.append(f"{grain:+d} зерн.")
        if wood:
            parts.append(f"{wood:+d} дер.")
        if rep:
            parts.append(f"+{rep} реп.")
        return "За ход: " + ("  ".join(parts) if parts else "изменений нет")
