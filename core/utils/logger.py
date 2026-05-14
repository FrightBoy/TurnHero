# core/utils/logger.py
"""
Модуль настройки логирования для TurnHero.
Создаёт именованный логгер с разделением вывода:
- Консоль: DEBUG (подробная отладка в реальном времени)
- Файл: INFO (чистый журнал действий, без спама отладки)
"""
import os
import logging
import sys
from typing import Optional


def setup_logger(
    level_console: int = logging.DEBUG,
    level_file: int = logging.INFO,
    log_dir: str = "logs",
    log_file: str = "turnhero.log",
    overwrite_per_session: bool = True
) -> logging.Logger:
    """
    Инициализирует и настраивает главный логгер проекта.
    Вызывается явно в main.py до старта Pygame.
    """
    # 1. Создаём директорию, если её нет
    os.makedirs(log_dir, exist_ok=True)

    # 2. Получаем именованный логгер (избегаем конфликтов с третьими библиотеками)
    logger = logging.getLogger("TurnHero")
    logger.setLevel(logging.DEBUG)  # Ловим всё, фильтрация на уровне хендлеров

    # Защита от повторной инициализации (например, при горячем перезапуске тестов)
    if logger.handlers:
        return logger

    # 3. Формат: полный, с датой, уровнем и именем модуля
    formatter = logging.Formatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 4. Консольный вывод (DEBUG по умолчанию)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level_console)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 5. Файловый вывод (INFO по умолчанию, UTF-8)
    file_path = os.path.join(log_dir, log_file)
    file_mode = "w" if overwrite_per_session else "a"
    file_handler = logging.FileHandler(file_path, mode=file_mode, encoding="utf-8")
    file_handler.setLevel(level_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    return logger


def get_sub_logger(module_name: str) -> logging.Logger:
    """
    Удобный хелпер для получения дочернего логгера.
    Пример: logger = get_sub_logger("entities.player") → имя: TurnHero.entities.player
    """
    return logging.getLogger(f"TurnHero.{module_name}")