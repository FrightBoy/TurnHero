# core/entities/npc.py
"""
Классы неигровых персонажей (NPC) и врагов (Enemy).
Наследуются от Entity. Содержат базовую логику взаимодействия и заглушки для AI/патрулирования.
Дроп и детальные статы вынесены в config/ и будут подгружаться через ID.
"""
import pygame
from enum import Enum
from typing import Optional, List, Tuple

from core.entities.entity import Entity
from core.utils.logger import get_sub_logger


class AIState(Enum):
    """Простое конечное автомат для поведения врагов."""
    IDLE = "idle"
    PATROL = "patrol"
    ALERT = "alert"  # Заглушка под реакцию на игрока


class NPC(Entity):
    """Статичный или интерактивный NPC. Отвечает за диалоги и квестовые триггеры."""

    def __init__(
            self,
            x: int,
            y: int,
            sprite: Optional[pygame.Surface],
            dialog_id: str = "default_npc",
            name: str = "NPC",
            hitbox_size: Optional[Tuple[int, int]] = None,
            hitbox_offset: Tuple[int, int] = (0, 0),
            layer: int = 1
    ):
        super().__init__(x, y, sprite, name, is_active=True, hitbox_size=hitbox_size, hitbox_offset=hitbox_offset,
                         layer=layer)
        self.logger = get_sub_logger(f"entities.npc.{name}")
        self.dialog_id: str = dialog_id
        self.is_interactive: bool = True

    def interact(self, player) -> None:
        """Вызывается состоянием Explore при нажатии E рядом с NPC."""
        if self.is_interactive:
            self.logger.info(f"NPC '{self.name}' активирован. Диалог ID: {self.dialog_id}")
            # Здесь будет запуск DialogBox через StateContext


class Enemy(Entity):
    """Враг с базовым AI, патрулированием и заготовкой под боевую систему."""

    def __init__(
            self,
            x: int,
            y: int,
            sprite: Optional[pygame.Surface],
            config_id: str,
            name: str = "Enemy",
            patrol_points: Optional[List[Tuple[int, int]]] = None,
            hitbox_size: Optional[Tuple[int, int]] = None,
            hitbox_offset: Tuple[int, int] = (0, 0),
            layer: int = 2
    ):
        super().__init__(x, y, sprite, name, is_active=True, hitbox_size=hitbox_size, hitbox_offset=hitbox_offset,
                         layer=layer)
        self.logger = get_sub_logger(f"entities.enemy.{name}")

        # Ссылка на JSON конфиг (items.json / enemies.json)
        self.config_id: str = config_id

        # AI и патрулирование
        self.ai_state: AIState = AIState.PATROL
        self.patrol_points: List[Tuple[int, int]] = patrol_points or [(x, y)]
        self._current_patrol_idx: int = 0
        self._patrol_timer: float = 0.0
        self._patrol_wait_time: float = 1.5  # секунд ожидания на точке

        # Боевая заглушка
        self.initiative_score: float = 0.0  # Рассчитается в battle_manager.py
        self.is_in_combat: bool = False

    def update(self, dt: float) -> None:
        """
        Базовый цикл AI. Для MVP: перемещение между точками патруля с паузами.
        Вызывается из Game._update(dt) только когда состояние != BATTLE.
        """
        if not self.is_active or self.is_in_combat:
            return

        self._patrol_timer += dt

        if self.ai_state == AIState.IDLE:
            if self._patrol_timer >= self._patrol_wait_time:
                self.ai_state = AIState.PATROL
                self._patrol_timer = 0.0
                self.logger.debug(f"{self.name} возобновляет патруль.")

        elif self.ai_state == AIState.PATROL:
            if not self._patrol_timer % 1.0 < dt:  # Проверка раз в секунду (оптимизация)
                return

            target = self.patrol_points[self._current_patrol_idx]
            dist = ((self.x - target[0]) ** 2 + (self.y - target[1]) ** 2) ** 0.5

            if dist < 5.0:  # Дошли до точки
                self.ai_state = AIState.IDLE
                self._current_patrol_idx = (self._current_patrol_idx + 1) % len(self.patrol_points)
                self._patrol_timer = 0.0
            else:
                # Простое движение к цели (в MVP без pathfinding)
                dx = target[0] - self.x
                dy = target[1] - self.y
                speed = 50.0 * dt  # пикселей/сек
                self.move(int(dx * speed / max(dist, 1)), int(dy * speed / max(dist, 1)))

    def enter_combat(self) -> None:
        """Переключает врага в боевой режим. Вызывается из ExploreState или TileMap."""
        self.is_in_combat = True
        self.ai_state = AIState.ALERT
        self.logger.info(f"{self.name} вступил в бой. Инициатива: {self.initiative_score}")

    def leave_combat(self) -> None:
        """Возвращает врага в режим исследования/патруля."""
        self.is_in_combat = False
        self.ai_state = AIState.IDLE