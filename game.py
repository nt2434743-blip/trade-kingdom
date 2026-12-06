# -*- coding: utf-8 -*-
"""Торговое королевство — игровая логика: ресурсы, здания, ходы, события.

Ресурсы: деньги, зерно, дерево, железо. Отдельно: люди и репутация.
Каждый уровень здания стоит в 1.8 раза дороже предыдущего (округление до 5).
Доход здания растёт линейно с уровнем.
Кухня — переработчик: ест зерно и железо, продаёт готовую еду за деньги.
Если сырья не хватает — работает вполсилы пропорционально имеющемуся.
"""
import json
import random

COST_GROWTH = 1.8  # во сколько раз уровень N+1 дороже уровня N


def _round5(x):
    return int(round(x / 5.0)) * 5


def scaled_cost(base_cost, level):
    """Стоимость постройки уровня level: level=0 — первая, 1 — улучшение и т.д."""
    mult = COST_GROWTH ** level
    return {res: max(_round5(v * mult), 1) for res, v in base_cost.items()}


BUILDINGS = {
    "lumbermill": {
        "name": "Лесопилка",
        "cost": {"money": 20},
        "income": {"wood": 3},
        "build_time": 1,
    },
    "mill": {
        "name": "Мельница",
        "cost": {"money": 30, "wood": 10},
        "income": {"grain": 4},
        "build_time": 1,
    },
    "market": {
        "name": "Рынок",
        "cost": {"money": 40},
        "income": {"money": 8},
        "build_time": 1,
    },
    "mine": {
        "name": "Шахта",
        "cost": {"money": 50, "wood": 20},
        "income": {"iron": 2},
        "build_time": 2,
    },
    "kitchen": {
        "name": "Кухня",
        "cost": {"money": 70, "wood": 30, "iron": 5},
        "income": {"money": 25, "grain": -8, "iron": -2},
        "rep": 1,
        "build_time": 2,
    },
    "granary": {
        "name": "Амбар",
        "cost": {"money": 40, "wood": 15},
        "income": {},
        "cap": 8,
        "build_time": 1,
    },
    "tavern": {
        "name": "Таверна",
        "cost": {"money": 90, "wood": 35, "iron": 10},
        "income": {"money": 12},
        "rep": 2,
        "build_time": 3,
    },
    "harbor": {
        "name": "Гавань",
        "cost": {"money": 160, "wood": 70, "iron": 30},
        "income": {"money": 28},
        "rep": 4,
        "build_time": 4,
    },
}


class GameState:
    """Состояние королевства: ресурсы, постройки, журнал событий."""

    def __init__(self):
        self.save_name = ""
        self.turn = 1
        self.money = 100
        self.grain = 15
        self.wood = 15
        self.iron = 0
        self.pop = 5
        self.rep = 0
        self.buildings = {}  # key -> {"level": int, "done_at": int}
        self.log = []

    # ---------- производные показатели ----------
    def capacity(self):
        """Вместимость: базовые 10 + амбары (только достроенные)."""
        cap = 10
        for key, b in self.buildings.items():
            spec = BUILDINGS.get(key)
            if spec and spec.get("cap") and b["done_at"] <= self.turn:
                cap += spec["cap"] * b["level"]
        return cap

    def cost_for(self, key):
        """Стоимость следующего уровня здания (с учётом роста)."""
        spec = BUILDINGS[key]
        b = self.buildings.get(key)
        level = b["level"] if b else 0
        return scaled_cost(spec["cost"], level)

    def is_building(self, key):
        b = self.buildings.get(key)
        return b is not None and b["done_at"] > self.turn

    # ---------- действия ----------
    def can_build(self, key):
        """(можно ли, причина отказа)."""
        if key not in BUILDINGS:
            return False, "нет такого здания"
        if self.is_building(key):
            return False, "уже строится"
        for res, need in self.cost_for(key).items():
            if getattr(self, res) < need:
                return False, f"не хватает {res}"
        return True, ""

    def build(self, key):
        ok, _why = self.can_build(key)
        if not ok:
            return False
        for res, need in self.cost_for(key).items():
            setattr(self, res, getattr(self, res) - need)
        b = self.buildings.get(key) or {"level": 0, "done_at": 0}
        b["level"] += 1
        b["done_at"] = self.turn + BUILDINGS[key]["build_time"]
        self.buildings[key] = b
        self._log(f"Начата стройка: {BUILDINGS[key]['name']}")
        return True

    # ---------- ход ----------
    def process_turn(self):
        self.turn += 1
        self._apply_income()
        self._population_step()
        self._events()
        self.money = max(0, self.money)
        self.grain = max(0, self.grain)
        self.wood = max(0, self.wood)
        self.iron = max(0, self.iron)
        self.pop = max(0, self.pop)

    def _apply_income(self):
        """Доходы и расходы достроенных зданий. Потребители работают вполсилы,
        если сырья меньше нужного: и расход, и доход пропорционально меньше."""
        for key, b in self.buildings.items():
            spec = BUILDINGS.get(key)
            if not spec or b["done_at"] > self.turn:
                continue
            lvl = b["level"]
            production = {r: v * lvl for r, v in spec.get("income", {}).items() if v > 0}
            needs = {r: -v * lvl for r, v in spec.get("income", {}).items() if v < 0}
            ratio = 1.0
            for res, need in needs.items():
                if need > 0:
                    ratio = min(ratio, getattr(self, res) / need)
            if ratio < 1:
                self._log(f"{spec['name']} работает вполсилы: не хватает сырья")
            for res, need in needs.items():
                setattr(self, res, getattr(self, res) - need * ratio)
            for res, val in production.items():
                setattr(self, res, getattr(self, res) + val * ratio)
            rep = spec.get("rep", 0) * lvl
            if rep and ratio > 0:
                self.rep += rep

    def _population_step(self):
        """Люди едят (pop // 2), платят налог (pop // 3) и прирастают,
        если зерна с запасом и есть место."""
        self.grain -= self.pop // 2
        if self.grain < 0:
            self.grain = 0
            if self.pop > 0:
                self.pop -= 1
                self._log("Голод! Жители покидают королевство")
        else:
            self.money += self.pop // 3  # налог с жителей
            if self.grain >= 6 + self.pop and self.pop < self.capacity():
                self.pop += 1

    def _events(self):
        roll = random.random()
        if roll < 0.06:
            self.grain += 10
            self._log("Урожайный год: +10 зерна")
        elif roll < 0.11:
            self.grain = int(self.grain * 0.75)
            self._log("Засуха: часть зерна погибла")
        elif roll < 0.16:
            self.grain = int(self.grain * 0.80)
            self._log("Крысы в амбарах: потери зерна")
        elif roll < 0.20:
            self.money += 15
            self._log("Найден клад: +15 монет")
        elif roll < 0.23:
            self.money += 20
            self._log("Прибыл купеческий караван: +20 монет")
        elif roll < 0.27:
            self.iron += 5
            self._log("Рудная жила: +5 железа")

    def _log(self, text):
        self.log.append(f"Ход {self.turn}: {text}")
        self.log = self.log[-30:]

    # ---------- сохранение (с миграцией старых слотов) ----------
    def save(self, path):
        data = {
            "save_name": self.save_name,
            "turn": self.turn,
            "money": self.money,
            "grain": self.grain,
            "wood": self.wood,
            "iron": self.iron,
            "pop": self.pop,
            "rep": self.rep,
            "buildings": {k: dict(v) for k, v in self.buildings.items()},
            "log": self.log[-30:],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        s = cls()
        s.save_name = data.get("save_name", "")
        s.turn = int(data.get("turn", 1))
        s.money = int(data.get("money", 100))
        s.grain = int(data.get("grain", 15))
        s.wood = int(data.get("wood", 15))
        s.iron = int(data.get("iron", 0))          # старые слоты: железа нет -> 0
        s.pop = int(data.get("pop", 5))
        s.rep = int(data.get("rep", 0))
        s.buildings = {}
        for key, b in data.get("buildings", {}).items():
            if key not in BUILDINGS:  # кузница из старых слотов выпадает
                continue
            s.buildings[key] = {"level": int(b.get("level", 1)),
                                "done_at": int(b.get("done_at", 0))}
        s.log = list(data.get("log", []))
        return s
