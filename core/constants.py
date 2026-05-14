# core/constants.py
"""
Глобальные константы проекта TurnHero.
Здесь хранятся настройки экрана, пути, цветовая палитра UI,
ключи статов, базовые значения и формулы преобразования (MVP-версия).
"""
import os
import pygame
from typing import Dict, Tuple

# ─────────────────────────────────────────────────────────────
# 📁 ПУТИ К РЕСУРСАМ И КОНФИГАМ (относительно core/constants.py)
# ─────────────────────────────────────────────────────────────
ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR: str = os.path.join(ROOT_DIR, "assets")
CONFIG_DIR: str = os.path.join(ROOT_DIR, "config")

IMAGES_DIR: str = os.path.join(ASSETS_DIR, "images")
CHARACTERS_DIR: str = os.path.join(IMAGES_DIR, "characters")
TILES_DIR: str = os.path.join(IMAGES_DIR, "tiles")
UI_DIR: str = os.path.join(IMAGES_DIR, "ui")

SOUNDS_DIR: str = os.path.join(ASSETS_DIR, "sounds")
FONTS_DIR: str = os.path.join(ASSETS_DIR, "fonts")

# ─────────────────────────────────────────────────────────────
# 🖥️ ЭКРАН И ТАЙМИНГ
# ─────────────────────────────────────────────────────────────
SCREEN_WIDTH: int = 800
SCREEN_HEIGHT: int = 600
TILE_SIZE: int = 32
FPS: int = 60
FRAME_TIME_MS: int = 1000 // FPS  # ~16мс на кадр

# ─────────────────────────────────────────────────────────────
# 🎨 ЦВЕТОВАЯ ПАЛИТРА ИНТЕРФЕЙСА И ИГРЫ
# ─────────────────────────────────────────────────────────────
# Фон и окружение
COLOR_BG: Tuple[int, int, int] = (18, 18, 24)
COLOR_MAP_BG: Tuple[int, int, int] = (10, 10, 15)
COLOR_TILE_HIGHLIGHT: Tuple[int, int, int] = (255, 255, 255)
COLOR_TILE_COLLISION: Tuple[int, int, int] = (80, 80, 90)

# UI Элементы
COLOR_UI_BG: Tuple[int, int, int] = (28, 28, 40)
COLOR_UI_BORDER: Tuple[int, int, int] = (65, 65, 90)
COLOR_UI_TEXT: Tuple[int, int, int] = (220, 225, 235)
COLOR_UI_TEXT_DIM: Tuple[int, int, int] = (140, 145, 155)
COLOR_UI_HIGHLIGHT: Tuple[int, int, int] = (245, 200, 60)  # Золотой (активный элемент)
COLOR_UI_SHADOW: Tuple[int, int, int, int] = (0, 0, 0, 128)     # Полупрозрачный тёмный

# Полоски ресурсов
COLOR_HP_FULL: Tuple[int, int, int] = (52, 195, 84)
COLOR_HP_LOW: Tuple[int, int, int] = (220, 60, 60)
COLOR_MP_FULL: Tuple[int, int, int] = (50, 120, 220)
COLOR_XP_FULL: Tuple[int, int, int] = (180, 110, 230)

# Боевой лог и уведомления
COLOR_DAMAGE: Tuple[int, int, int] = (240, 70, 70)
COLOR_HEAL: Tuple[int, int, int] = (80, 220, 120)
COLOR_MISS: Tuple[int, int, int] = (150, 150, 160)
COLOR_CRIT: Tuple[int, int, int] = (255, 180, 0)

# ─────────────────────────────────────────────────────────────
# 📊 СИСТЕМА СТАТОВ (MVP)
# ─────────────────────────────────────────────────────────────
# Первичные (Primary)
STAT_PRIMARY: Tuple[str, ...] = ("STR", "CON", "DEX", "WIT", "INT", "MEN")

# Вторичные/Расчётные (Secondary/Derived)
STAT_SECONDARY: Tuple[str, ...] = (
    "HP", "MP",
    "P_ATK", "P_DEF",
    "M_ATK", "M_DEF",
    "P_ACC", "M_ACC",
    "P_CRIT", "M_CRIT",
    "EVASION", "MOVEMENT", "WEIGHT"
)

# Базовые значения героя (будут перезаписаны/дополнены из config/items.json или при инициализации)
BASE_HERO_STATS: Dict[str, int | float] = {
    "STR": 10, "CON": 10, "DEX": 10, "WIT": 10, "INT": 10, "MEN": 10,
    # Вторичные статы рассчитываются динамически. 0 = placeholder.
    "HP": 0, "MP": 0, "P_ATK": 0, "P_DEF": 0, "M_ATK": 0, "M_DEF": 0,
    "P_ACC": 0, "M_ACC": 0, "P_CRIT": 0, "M_CRIT": 0, "EVASION": 0,
    "MOVEMENT": 0, "WEIGHT": 0
}

# MVP-коэффициенты конверсии (позже можно вынести в damage_calc.py или конфиг)
CON_TO_HP_MULT: int = 10          # +10 HP за 1 CON
MEN_TO_MP_MULT: int = 5           # +5 MP за 1 MEN
STR_TO_P_ATK_MULT: float = 1.5    # +1.5 P.Atk за 1 STR
INT_TO_M_ATK_MULT: float = 1.5    # +1.5 M.Atk за 1 INT
CON_TO_P_DEF_MULT: float = 0.8    # +0.8 P.Def за 1 CON
MEN_TO_M_DEF_MULT: float = 0.8    # +0.8 M.Def за 1 MEN
DEX_TO_P_CRIT_MULT: float = 0.02  # +2% P.Crit за 1 DEX
WIT_TO_M_CRIT_MULT: float = 0.02  # +2% M.Crit за 1 WIT
CON_TO_WEIGHT_MULT: int = 5       # +5 грузоподъёмности за 1 CON

# ─────────────────────────────────────────────────────────────
# ⚔️ ПРАВИЛА БОЯ И ПЕРЕМЕЩЕНИЯ
# ─────────────────────────────────────────────────────────────
MOVEMENT_DIVISOR: int = 5   # Каждые 5 MOVEMENT = 1 клетка за ход (исследование)
BATTLE_INIT_DIVISOR: int = 5 # Инициатива в бою = DEX / 5
BASE_TURN_DURATION_MS: int = 800 # Базовая длительность хода в бою (уменьшается от инициативы)

# ─────────────────────────────────────────────────────────────
# 🎮 УПРАВЛЕНИЕ (MVP)
# ─────────────────────────────────────────────────────────────
KEY_UP: int = pygame.K_w
KEY_DOWN: int = pygame.K_s
KEY_LEFT: int = pygame.K_a
KEY_RIGHT: int = pygame.K_d
KEY_INTERACT: int = pygame.K_e
KEY_MENU: int = pygame.K_ESCAPE
KEY_CONFIRM: int = pygame.K_RETURN
KEY_CANCEL: int = pygame.K_BACKSPACE

# ─────────────────────────────────────────────────────────────
# 🐞 ОТЛАДКА
# ─────────────────────────────────────────────────────────────
DEBUG_MODE: bool = False
DEBUG_DRAW_HITBOXES: bool = False
DEBUG_SHOW_FPS: bool = False