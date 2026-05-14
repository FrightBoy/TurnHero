# core/entities/entity.py
"""
Базовый класс Entity для всех игровых объектов.
Не наследуется от pygame.sprite.Sprite для максимальной гибкости и ручного управления отрисовкой/коллизиями.
"""
import pygame
from typing import Optional, Tuple
from core.utils.logger import get_sub_logger
from core.engine.camera import Camera


class Entity:
    def __init__(
            self,
            x: int,
            y: int,
            sprite: Optional[pygame.Surface],
            name: str = "entity",
            is_active: bool = True,
            hitbox_size: Optional[Tuple[int, int]] = None,
            hitbox_offset: Tuple[int, int] = (0, 0),
            layer: int = 0
    ):
        self.logger = get_sub_logger(f"entities.{name}")

        # Позиция в мире (в пикселях, привязка к сетке тайлов осуществляется на уровне логики)
        self.x: int = x
        self.y: int = y

        # Визуальное представление
        self.sprite: Optional[pygame.Surface] = sprite
        self.layer: int = layer  # Для сортировки отрисовки (0 = земля, 1 = объекты, 2 = персонажи)

        # Состояние
        self.name: str = name
        self.is_active: bool = is_active

        # ─────────────────────────────────────────────────────────────
        # 🎯 ХИТБОКС (отдельный от спрайта для точных коллизий)
        # ─────────────────────────────────────────────────────────────
        sprite_w, sprite_h = (sprite.get_width(), sprite.get_height()) if sprite else (32, 32)
        h_w, h_h = hitbox_size if hitbox_size else (sprite_w, sprite_h)

        self._hitbox_offset: Tuple[int, int] = hitbox_offset
        self.hitbox: pygame.Rect = pygame.Rect(
            x + hitbox_offset[0],
            y + hitbox_offset[1],
            h_w, h_h
        )

    @property
    def center(self) -> Tuple[int, int]:
        """Центр хитбокса (удобно для камеры и боевой системы)."""
        return self.hitbox.center

    def update(self, dt: float) -> None:
        """
        Обновление логики сущности.
        В MVP вызывается каждый кадр, но в пошаговых состояниях обычно простаивает.
        Переопределяется в Player, Enemy, NPC.
        """
        pass

    def draw(self, screen: pygame.Surface, camera: Camera) -> None:
        """Отрисовка спрайта с учётом смещения камеры."""
        if not self.is_active or self.sprite is None:
            return

        # Rect для рендера (использует x, y, а не hitbox)
        render_rect = pygame.Rect(self.x, self.y, self.sprite.get_width(), self.sprite.get_height())
        screen.blit(self.sprite, camera.apply(render_rect))

    def move(self, dx: int, dy: int) -> None:
        """
        Смещение сущности. Автоматически обновляет hitbox.
        dx, dy: шаг в пикселях (обычно кратно TILE_SIZE).
        """
        self.x += dx
        self.y += dy
        self.hitbox.topleft = (
            self.x + self._hitbox_offset[0],
            self.y + self._hitbox_offset[1]
        )

    def collides_with(self, other_rect: pygame.Rect) -> bool:
        """Проверка пересечения хитбокса с другим Rect (тайлом, врагом, стеной)."""
        return self.hitbox.colliderect(other_rect)

    def get_bounds(self) -> pygame.Rect:
        """Возвращает копию текущего хитбокса для внешних систем (физика, AI, UI)."""
        return self.hitbox.copy()