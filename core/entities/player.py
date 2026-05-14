# core/entities/player.py
"""
Класс игрока (Player).
Наследуется от Entity, управляет статами, HP/MP и логикой пиксельного перемещения.
Ввод и обработка команд вынесены в состояние Explore. Игрок только реагирует и обновляет состояние.
"""
import pygame
from dataclasses import dataclass, field
from typing import Optional, Tuple

from core.entities.entity import Entity
from core.constants import (
    CON_TO_HP_MULT, MEN_TO_MP_MULT, STR_TO_P_ATK_MULT, INT_TO_M_ATK_MULT,
    CON_TO_P_DEF_MULT, MEN_TO_M_DEF_MULT, DEX_TO_P_CRIT_MULT, WIT_TO_M_CRIT_MULT,
    CON_TO_WEIGHT_MULT
)
from core.utils.logger import get_sub_logger


@dataclass
class PlayerStats:
    """
    Контейнер статов игрока.
    Первичные статы задаются вручную. Вторичные вычисляются автоматически по формулам из constants.py.
    """
    # ─────────────────────────────────────────────────────────────
    # 🟢 ПЕРВИЧНЫЕ (Primary)
    # ─────────────────────────────────────────────────────────────
    STR: int = 10
    CON: int = 10
    DEX: int = 10
    WIT: int = 10
    INT: int = 10
    MEN: int = 10

    # ─────────────────────────────────────────────────────────────
    # 🔵 ВТОРИЧНЫЕ (Derived)
    # ─────────────────────────────────────────────────────────────
    HP: int = field(init=False)
    MP: int = field(init=False)
    P_ATK: float = field(init=False)
    P_DEF: float = field(init=False)
    M_ATK: float = field(init=False)
    M_DEF: float = field(init=False)
    P_ACC: float = field(init=False)
    M_ACC: float = field(init=False)
    P_CRIT: float = field(init=False)
    M_CRIT: float = field(init=False)
    EVASION: float = field(init=False)
    MOVEMENT: float = field(init=False)
    WEIGHT: float = field(init=False)

    def __post_init__(self) -> None:
        self.recalculate()

    def recalculate(self) -> None:
        """Пересчёт всех вторичных статов на основе первичных и глобальных множителей."""
        self.HP = self.CON * CON_TO_HP_MULT
        self.MP = self.MEN * MEN_TO_MP_MULT

        self.P_ATK = self.STR * STR_TO_P_ATK_MULT
        self.M_ATK = self.INT * INT_TO_M_ATK_MULT

        self.P_DEF = self.CON * CON_TO_P_DEF_MULT
        self.M_DEF = self.MEN * MEN_TO_M_DEF_MULT

        self.P_CRIT = self.DEX * DEX_TO_P_CRIT_MULT
        self.M_CRIT = self.WIT * WIT_TO_M_CRIT_MULT

        self.WEIGHT = self.CON * CON_TO_WEIGHT_MULT

        # Базовые значения для MVP (можно расширить формулами позже)
        self.P_ACC = 100.0
        self.M_ACC = 100.0
        self.EVASION = self.DEX * 0.02  # 2% за 1 DEX
        self.MOVEMENT = float(self.DEX)  # Делитель применяется на уровне логики хода


class Player(Entity):
    def __init__(
            self,
            x: int,
            y: int,
            sprite: Optional[pygame.Surface],
            name: str = "Hero",
            hitbox_size: Optional[Tuple[int, int]] = None,
            hitbox_offset: Tuple[int, int] = (0, 0),
            layer: int = 2
    ):
        super().__init__(x, y, sprite, name, is_active=True, hitbox_size=hitbox_size, hitbox_offset=hitbox_offset,
                         layer=layer)
        self.logger = get_sub_logger(f"entities.{name}")

        # ─────────────────────────────────────────────────────────────
        # 📊 СТАТЫ И РЕСУРСЫ
        # ─────────────────────────────────────────────────────────────
        self.stats = PlayerStats()
        self.current_hp: int = self.stats.HP
        self.current_mp: int = self.stats.MP

        # ─────────────────────────────────────────────────────────────
        # 🚶 ПИКСЕЛЬНОЕ ПЕРЕМЕЩЕНИЕ (подготовка к плавной анимации)
        # ─────────────────────────────────────────────────────────────
        self.is_moving: bool = False
        self.move_speed: float = 200.0  # пикселей в секунду
        self._move_target: Optional[Tuple[int, int]] = None

        self.logger.debug(
            f"Игрок '{name}' создан. HP: {self.current_hp}/{self.stats.HP}, "
            f"MP: {self.current_mp}/{self.stats.MP}, STR: {self.stats.STR}"
        )

    def update(self, dt: float) -> None:
        """
        Обновление состояния игрока.
        Обрабатывает плавную интерполяцию движения, если активна.
        Вызывается из Game._update(dt).
        """
        if self.is_moving and self._move_target:
            dx = self._move_target[0] - self.x
            dy = self._move_target[1] - self.y
            dist = (dx ** 2 + dy ** 2) ** 0.5

            if dist > 0.5:  # Минимальный порог для завершения шага
                step = self.move_speed * dt
                ratio = min(step / dist, 1.0)

                self.x += int(dx * ratio)
                self.y += int(dy * ratio)

                # Синхронизация хитбокса
                self.hitbox.topleft = (self.x, self.y)
            else:
                self.x, self.y = self._move_target
                self.hitbox.topleft = (self.x, self.y)
                self.is_moving = False
                self._move_target = None
                self.logger.debug("Пиксельное перемещение завершено.")

    def start_move(self, dx: int, dy: int) -> bool:
        """
        Инициирует перемещение на dx, dy пикселей.
        Вызывается из ExploreState при обработке ввода.
        Возвращает True, если движение успешно инициировано.
        """
        if self.is_moving or not self.is_active:
            return False

        self._move_target = (self.x + dx, self.y + dy)
        self.is_moving = True
        return True

    def take_damage(self, amount: float, is_magic: bool = False) -> float:
        """
        Расчёт и применение урона с учётом защиты.
        Возвращает фактически полученный урон.
        """
        defense = self.stats.M_DEF if is_magic else self.stats.P_DEF
        actual_dmg = max(1.0, amount - defense)
        self.current_hp = max(0, self.current_hp - actual_dmg)

        if self.current_hp <= 0:
            self.is_active = False
            self.logger.warning("Игрок получил смертельный урон.")
        return actual_dmg

    def heal(self, amount: int) -> int:
        """Восстановление HP. Возвращает фактически восстановленное значение."""
        old_hp = self.current_hp
        self.current_hp = min(self.stats.HP, self.current_hp + amount)
        return self.current_hp - old_hp

    def spend_mp(self, amount: int) -> bool:
        """Списание маны. Возвращает True, если маны достаточно."""
        if self.current_mp >= amount:
            self.current_mp -= amount
            return True
        return False

    def restore_resources(self) -> None:
        """Полное восстановление HP и MP (например, после боя или у точки сохранения)."""
        self.current_hp = self.stats.HP
        self.current_mp = self.stats.MP

    def recalculate_stats(self) -> None:
        """
        Пересчёт статов при экипировке/левел-апе.
        Корректирует текущие HP/MP, если максимальные значения изменились.
        """
        self.stats.recalculate()
        self.current_hp = min(self.current_hp, self.stats.HP)
        self.current_mp = min(self.current_mp, self.stats.MP)