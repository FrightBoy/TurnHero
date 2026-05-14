# core/utils/resource_manager.py
"""
Менеджер ресурсов с асинхронной загрузкой и раздельными кэшами.
Потокобезопасен, не блокирует основной игровой цикл при загрузке ассетов.
Возвращает плейсхолдеры/заглушки до момента полной загрузки или при ошибке.
"""
import os
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Dict, Optional, Union, Any
import pygame


class ResourceManager:
    def __init__(self):
        self.logger = logging.getLogger("TurnHero.Resources")

        # Раздельные кэши
        self._image_cache: Dict[str, pygame.Surface] = {}
        self._sound_cache: Dict[str, pygame.mixer.Sound] = {}
        self._music_cache: Dict[str, str] = {}  # Для музыки храним пути (pygame.mixer.music - синглтон)

        # Асинхронный пул потоков
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="ResLoader")
        self._pending: Dict[str, Future] = {}
        self._lock = threading.Lock()

        # Плейсхолдер для изображений (магентовый квадрат)
        self._img_placeholder = pygame.Surface((32, 32), pygame.SRCALPHA)
        self._img_placeholder.fill((255, 0, 255, 180))

        # Заглушка для звука (тихий пустой буфер)
        self._sound_placeholder = pygame.mixer.Sound(buffer=b"\x00" * 1000)
        self._sound_placeholder.set_volume(0.0)

        self.logger.info("ResourceManager инициализирован. Потоки загрузки готовы.")

    def request_load(self, res_id: str, filepath: str, res_type: str = "image") -> None:
        """
        Ставит ресурс в очередь фоновой загрузки.
        res_type: 'image', 'sound', 'music'
        """
        with self._lock:
            if self._is_cached(res_id) or res_id in self._pending:
                return  # Уже загружен или в процессе

            self.logger.debug(f"Запрос загрузки: '{res_id}' -> {filepath}")
            self._pending[res_id] = self._executor.submit(self._worker_load, filepath, res_type)

    def get_image(self, res_id: str) -> pygame.Surface:
        """Возвращает Surface по ID. Если не готов/не найден → плейсхолдер."""
        return self._get_res(res_id, self._image_cache, "image")

    def get_sound(self, res_id: str) -> pygame.mixer.Sound:
        """Возвращает Sound по ID. Если не готов/не найден → тихая заглушка."""
        return self._get_res(res_id, self._sound_cache, "sound")

    def get_music(self, res_id: str) -> Optional[str]:
        """Возвращает путь к музыке для pygame.mixer.music.load()."""
        return self._get_res(res_id, self._music_cache, "music")

    def _worker_load(self, filepath: str, res_type: str) -> Optional[Any]:
        """Внутренний метод, выполняемый в фоновом потоке."""
        try:
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"Файл не найден: {filepath}")

            if res_type == "image":
                return pygame.image.load(filepath).convert_alpha()
            elif res_type == "sound":
                return pygame.mixer.Sound(filepath)
            elif res_type == "music":
                return filepath
            else:
                raise ValueError(f"Неизвестный тип ресурса: {res_type}")
        except Exception as e:
            self.logger.warning(f"Ошибка загрузки '{res_type}' ({filepath}): {e}")
            return None

    def _is_cached(self, res_id: str) -> bool:
        """Проверка наличия в любом из кэшей."""
        return (res_id in self._image_cache or
                res_id in self._sound_cache or
                res_id in self._music_cache)

    def _get_res(self, res_id: str, cache: Dict, res_type: str) -> Union[pygame.Surface, pygame.mixer.Sound, str, None]:
        """Универсальный получатель с проверкой статуса Future."""
        with self._lock:
            # 1. Проверяем готовый кэш
            if res_id in cache:
                return cache[res_id]

            # 2. Проверяем завершённые Future
            if res_id in self._pending:
                future = self._pending[res_id]
                if future.done():
                    result = future.result()
                    del self._pending[res_id]
                    if result is not None:
                        cache[res_id] = result
                        return result
                    else:
                        self.logger.warning(f"Загрузка '{res_id}' завершилась с ошибкой. Использую заглушку.")

            # 3. Ресурс ещё грузится или не найден → возвращаем placeholder/заглушку
            if res_type == "image":
                return self._img_placeholder
            elif res_type == "sound":
                return self._sound_placeholder
            else:
                return None

    def shutdown(self) -> None:
        """Корректная остановка пула потоков при выходе из игры."""
        self.logger.info("Завершение работы ResourceManager...")
        self._executor.shutdown(wait=False)
        self._pending.clear()