# core/engine/camera.py
"""
Камера с плавным следованием за целью и ограничением границами карты.
Использует экспоненциальное сглаживание, не зависящее от FPS.
"""
import pygame
from typing import Optional
from core.utils.logger import get_sub_logger


class Camera:
    def __init__(self, screen_width: int, screen_height: int, map_rect: pygame.Rect, lerp_speed: float = 5.0):
        self.logger = get_sub_logger("engine.camera")

        # Область видимости камеры (равна размеру экрана)
        self.rect: pygame.Rect = pygame.Rect(0, 0, screen_width, screen_height)

        # Границы мира, за которые камера не может выехать
        self.map_rect: pygame.Rect = map_rect

        # Коэффициент сглаживания (чем выше, тем быстрее камера "догоняет" цель)
        self.lerp_speed: float = lerp_speed

        self.logger.debug(
            f"Камера инициализирована: {screen_width}x{screen_height}, "
            f"границы: {map_rect.width}x{map_rect.height}, "
            f"скорость сглаживания: {lerp_speed}"
        )

    def update(self, target_rect: pygame.Rect, dt: float) -> None:
        """
        Обновляет позицию камеры относительно цели.
        dt: время между кадрами в секундах (frame-rate independent).
        """
        if dt <= 0.0:
            return

        # 1. Вычисляем целевую позицию (центрируем камеру на цели)
        target_x = target_rect.centerx - self.rect.width // 2
        target_y = target_rect.centery - self.rect.height // 2

        # 2. Ограничиваем целевую позицию границами карты
        target_x = max(self.map_rect.left, min(target_x, self.map_rect.right - self.rect.width))
        target_y = max(self.map_rect.top, min(target_y, self.map_rect.bottom - self.rect.height))

        # 3. Плавная интерполяция (экспоненциальное сглаживание)
        # factor стремится к 1.0 при больших dt, к 0.0 при малых → стабильно при любом FPS
        factor = 1.0 - (1.0 - (1.0 / self.lerp_speed)) ** (dt * 60.0)
        factor = max(0.0, min(factor, 1.0))  # Clamp на случай аномалий dt

        self.rect.x += (target_x - self.rect.x) * factor
        self.rect.y += (target_y - self.rect.y) * factor

    def apply(self, rect: pygame.Rect) -> pygame.Rect:
        """
        Смещает переданный Rect относительно текущей позиции камеры.
        Используется при отрисовке: `screen.blit(surface, camera.apply(entity.rect))`
        """
        return rect.move(-self.rect.x, -self.rect.y)