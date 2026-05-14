# core/world/tilemap.py
"""
Отрисовка и коллизии тайловой карты.
Кэширует слои в pygame.Surface для повышения производительности.
Использует координатную сетку для мгновенной проверки столкновений.
"""
import pygame
from typing import Dict, List, Set, Tuple
from core.world.map_loader import MapData
from core.engine.camera import Camera
from core.utils.logger import get_sub_logger

# Приоритет отрисовки. Слои, отсутствующие в списке, будут добавлены в конец.
LAYER_DRAW_ORDER = ['background', 'ground', 'objects', 'foreground']


class TileMap:
    def __init__(
        self,
        map_data: MapData,
        tile_surfaces: Dict[int, pygame.Surface]
    ):
        """
        :param map_data: Структура карты из MapLoader
        :param tile_surfaces: Dict[GID -> pygame.Surface] изображения тайлов
        """
        self.logger = get_sub_logger("world.tilemap")
        self.map_data = map_data
        self.tile_surfaces = tile_surfaces
        self.tile_size = map_data.tile_size
        self.width_px = map_data.width * self.tile_size
        self.height_px = map_data.height * self.tile_size

        # Кэш отрендеренных слоёв
        self._cached_layers: Dict[str, pygame.Surface] = {}
        self._sorted_layer_names: List[str] = []

        # Быстрая сетка коллизий: {(tile_x, tile_y), ...}
        self._collision_grid: Set[Tuple[int, int]] = set()

        self._build_cache()
        self.logger.info(f"TileMap инициализирован: {map_data.width}x{map_data.height} тайлов.")

    def _build_cache(self) -> None:
        # 1. Сортировка слоёв по заданному приоритету
        self._sorted_layer_names = sorted(
            self.map_data.layers.keys(),
            key=lambda name: LAYER_DRAW_ORDER.index(name) if name in LAYER_DRAW_ORDER else len(LAYER_DRAW_ORDER)
        )
        self.logger.debug(f"Порядок отрисовки слоёв: {self._sorted_layer_names}")

        # 2. Пре-рендер каждого слоя в отдельный Surface
        full_size = (self.width_px, self.height_px)
        for layer_name in self._sorted_layer_names:
            layer_surf = pygame.Surface(full_size, pygame.SRCALPHA)
            grid = self.map_data.layers[layer_name]

            for ty, row in enumerate(grid):
                for tx, gid in enumerate(row):
                    if gid == 0:
                        continue

                    # Регистрируем коллизионные тайлы
                    if gid in self.map_data.collision_gids:
                        self._collision_grid.add((tx, ty))

                    # Отрисовка тайла
                    tile_img = self.tile_surfaces.get(gid)
                    if tile_img:
                        layer_surf.blit(tile_img, (tx * self.tile_size, ty * self.tile_size))
                    else:
                        self.logger.warning(f"Отсутствует изображение для GID {gid} (слой: {layer_name})")

            self._cached_layers[layer_name] = layer_surf

    def draw(self, screen: pygame.Surface, camera: Camera) -> None:
        """Отрисовка кэшированных слоёв с учётом смещения камеры."""
        offset = (-camera.rect.x, -camera.rect.y)
        cam_rect = camera.rect

        # Пропускаем отрисовку, если камера полностью за пределами карты
        if cam_rect.right < 0 or cam_rect.left > self.width_px or \
           cam_rect.bottom < 0 or cam_rect.top > self.height_px:
            return

        for layer_name in self._sorted_layer_names:
            screen.blit(self._cached_layers[layer_name], offset)

    def is_collision(self, x: int, y: int, width: int, height: int) -> bool:
        """
        Проверяет, пересекается ли заданный прямоугольник с коллизионными тайлами.
        :param x, y: Верхний левый угол в пикселях (обычно hitbox.topleft)
        :param width, height: Размеры прямоугольника
        :return: True, если есть пересечение с препятствием
        """
        start_tx = max(0, x // self.tile_size)
        end_tx = min(self.map_data.width - 1, (x + width - 1) // self.tile_size)
        start_ty = max(0, y // self.tile_size)
        end_ty = min(self.map_data.height - 1, (y + height - 1) // self.tile_size)

        for ty in range(start_ty, end_ty + 1):
            for tx in range(start_tx, end_tx + 1):
                if (tx, ty) in self._collision_grid:
                    return True
        return False

    @property
    def spawn_point(self) -> Tuple[int, int]:
        """Координаты точки спавна в пикселях."""
        return self.map_data.spawn_point

    @property
    def bounds(self) -> Tuple[int, int]:
        """Размеры карты в пикселях (width, height)."""
        return self.width_px, self.height_px