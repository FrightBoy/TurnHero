# core/main.py
"""
Точка входа в игру TurnHero.
Инициализирует Pygame, создаёт окно, настраивает таймер и запускает Game Loop.
Все критические ошибки перехватываются, логируются и завершают процесс с кодом 1.
"""
import sys
import os
import logging
import pygame

from core.constants import SCREEN_WIDTH, SCREEN_HEIGHT, UI_DIR

# Базовый логгер для перехвата ошибок ДО инициализации полноценного логгера в Game
logging.basicConfig(
    level=logging.DEBUG,
    format="[%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)]
)


def main() -> None:
    try:
        # 1. Инициализация подсистем Pygame
        pygame.init()
        pygame.font.init()
        pygame.mixer.init()

        # 2. Создание окна
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("TurnHero (MVP)")

        # 3. Загрузка иконки (с безопасным фоллбэком)
        icon_path = os.path.join(UI_DIR, "icon.png")
        if os.path.exists(icon_path):
            pygame.display.set_icon(pygame.image.load(icon_path))
        else:
            logging.warning("Иконка не найдена в '%s'. Используется стандартная.", icon_path)

        # 4. Таймер и запуск ядра игры
        clock = pygame.time.Clock()

        # Импортируем Game внутри try, чтобы отлавливать ошибки импорта/инициализации
        from core.engine.game import Game
        game = Game(screen, clock)
        game.run()

    except SystemExit:
        pass  # Позволяем штатному выходу завершиться без лишнего лога
    except Exception as e:
        logging.critical("Критическая ошибка при запуске: %s", e, exc_info=True)
        sys.exit(1)
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()