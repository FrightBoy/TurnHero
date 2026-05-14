# core/engine/game.py
"""
Основной класс ядра игры TurnHero.
Управляет игровым циклом, таймингом, отладочными флагами и делегирует логику StateMachine.
"""
import pygame
import logging
from typing import List

from core.constants import FPS, COLOR_BG
from core.utils.resource_manager import ResourceManager
from core.engine.state_machine import StateManager  # Будет создан следующим шагом


class Game:
    def __init__(self, screen: pygame.Surface, clock: pygame.time.Clock, state_manager: StateManager):
        self.screen: pygame.Surface = screen
        self.clock: pygame.time.Clock = clock
        self.state_manager: StateManager = state_manager
        self.running: bool = False

        # Логгер ядра (конфигурация расширится в utils/logger.py позже)
        self.logger: logging.Logger = logging.getLogger("TurnHero.Core")
        self.logger.info("Ядро игры инициализировано.")

        # Менеджер ресурсов (ленивая загрузка/кэширование будет внутри)
        self.resource_manager: ResourceManager = ResourceManager()

        # Дебаг-флаги
        self.debug_fps: bool = False
        self.debug_hitboxes: bool = False

    def run(self) -> None:
        """Запуск основного игрового цикла."""
        self.running = True
        self.state_manager.start()

        # dt для первого кадра = 0
        dt: float = 0.0

        try:
            while self.running:
                # 1. Сбор и фильтрация событий
                events: List[pygame.event.Event] = pygame.event.get()
                self._handle_events(events)

                # 2. Обновление логики состояний
                self._update(dt)

                # 3. Отрисовка кадра
                self._draw()

                # 4. Лок FPS и расчёт dt для СЛЕДУЮЩЕГО кадра (размещён в конце цикла, как просил)
                dt = self.clock.tick(FPS) / 1000.0

        except Exception as e:
            self.logger.critical("Критическая ошибка в игровом цикле: %s", e, exc_info=True)
            raise
        finally:
            self.state_manager.cleanup()
            self.logger.info("Игровой цикл завершен. Очистка ресурсов.")

    def _handle_events(self, events: List[pygame.event.Event]) -> None:
        """Обработка системных и отладочных событий. Игровые делегируются в StateMachine."""
        for event in events:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F1:
                    self.debug_fps = not self.debug_fps
                elif event.key == pygame.K_F2:
                    self.debug_hitboxes = not self.debug_hitboxes

        # Передаём все события активному состоянию
        self.state_manager.handle_events(events)

    def _update(self, dt: float) -> None:
        """Обновление логики с учётом времени между кадрами."""
        self.state_manager.update(dt)

    def _draw(self) -> None:
        """Отрисовка кадра и дебаг-оверлея."""
        self.screen.fill(COLOR_BG)
        self.state_manager.draw(self.screen)

        # Дебаг-оверлей FPS
        if self.debug_fps:
            font = pygame.font.SysFont("consolas", 14)
            fps_txt = font.render(f"FPS: {int(self.clock.get_fps())}", True, (255, 255, 0))
            self.screen.blit(fps_txt, (10, 10))

        pygame.display.flip()