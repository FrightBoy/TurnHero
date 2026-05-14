# core/world/map_loader.py
"""
Загрузчик карт в формате Tiled (.tmx).
Использует pytmx для парсинга, извлекает тайловые слои, коллизии по свойствам,
объектный слой (спавн, враги, NPC, переходы) и возвращает строго типизированную структуру.
"""
import os
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple, Any, Optional
import pytmx

from core.utils.logger import get_sub_logger


@dataclass
class MapData:
    """
    Стандартизированный контейнер данных карты.
    Используется TileMap, Area и Game для инициализации мира.
    """
    width: int                      # Ширина в тайлах
    height: int                     # Высота в тайлах
    tile_size: int                  # Размер тайла в пикселях
    layers: Dict[str, List[List[int]]]  # Имя слоя -> 2D сетка GID
    collision_gids: Set[int]        # GID тайлов с property.collision=True
    spawn_point: Tuple[int, int]    # (x, y) в пикселях
    map_objects: List[Dict[str, Any]]  # Распарсенные объекты Tiled


def _parse_bool_property(value: Any) -> bool:
    """Безопасный парсер булевых свойств из Tiled (строки 'true'/'1' -> bool)."""
    if isinstance(value, bool):
        return value
    return str(value).lower() in ("true", "1", "yes")


class MapLoader:
    def __init__(self):
        self.logger = get_sub_logger("world.map_loader")

    def load(self, filepath: str) -> MapData:
        """
        Загружает и парсит TMX-карту.
        Raises: FileNotFoundError, ValueError, pytmx.TiledError
        """
        if not os.path.exists(filepath):
            self.logger.error(f"Файл карты не найден: {filepath}")
            raise FileNotFoundError(f"Map file not found: {filepath}")

        try:
            self.logger.info(f"Начало загрузки карты: {filepath}")
            tmx = pytmx.load_pygame(filepath, pixelalpha=True)

            if tmx.width <= 0 or tmx.height <= 0:
                raise ValueError("Некорректные размеры карты (width/height <= 0)")

            layers_data: Dict[str, List[List[int]]] = {}
            all_gids: Set[int] = set()
            spawn_point: Optional[Tuple[int, int]] = None
            map_objects: List[Dict[str, Any]] = []

            for layer in tmx.visible_layers:
                # ─────────────────────────────────────────────────────
                # 🗺️ ТАЙЛОВЫЕ СЛОИ
                # ─────────────────────────────────────────────────────
                if hasattr(layer, "data"):
                    gid_matrix = []
                    for y in range(tmx.height):
                        row = []
                        for x in range(tmx.width):
                            gid = layer.data[y][x]
                            if gid > 0:
                                all_gids.add(gid)
                            row.append(gid)
                        gid_matrix.append(row)
                    layers_data[layer.name] = gid_matrix

                # ─────────────────────────────────────────────────────
                # 📦 ОБЪЕКТНЫЙ СЛОЙ (спавн, враги, NPC, триггеры)
                # ─────────────────────────────────────────────────────
                elif hasattr(layer, "objects"):
                    for obj in layer.objects:
                        obj_data = {
                            "id": obj.id,
                            "name": obj.name or "",
                            "type": obj.type or "",
                            "x": obj.x,
                            "y": obj.y,
                            "width": obj.width,
                            "height": obj.height,
                            "properties": obj.properties or {}
                        }
                        map_objects.append(obj_data)

                        # Поиск точки спавна
                        if obj.name == "spawn" or obj.type == "spawn":
                            spawn_point = (obj.x, obj.y)

            if not spawn_point:
                self.logger.warning("Точка 'spawn' не найдена в объектном слое. Используется (0, 0).")
                spawn_point = (0, 0)

            # ─────────────────────────────────────────────────────
            # 🧱 КОЛЛИЗИИ (по свойству тайла collision=True)
            # ─────────────────────────────────────────────────────
            collision_gids: Set[int] = set()
            for gid in all_gids:
                props = tmx.get_tile_properties_by_gid(gid)
                if props and _parse_bool_property(props.get("collision", False)):
                    collision_gids.add(gid)

            self.logger.info(
                f"Карта загружена успешно: {tmx.width}x{tmx.height}, "
                f"слоев: {len(layers_data)}, коллизий: {len(collision_gids)}"
            )

            return MapData(
                width=tmx.width,
                height=tmx.height,
                tile_size=tmx.tilewidth,
                layers=layers_data,
                collision_gids=collision_gids,
                spawn_point=spawn_point,
                map_objects=map_objects
            )

        except pytmx.TiledError as e:
            self.logger.error(f"Ошибка парсинга структуры TMX: {e}")
            raise ValueError(f"Invalid Tiled map format: {e}") from e
        except Exception as e:
            self.logger.error(f"Неожиданная ошибка при загрузке карты: {e}", exc_info=True)
            raise