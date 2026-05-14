# core/world/area.py
"""
Менеджер игровой локации (Area).
Создаётся один раз на карту. Управляет TileMap, камерой, NPC, врагами и триггерами.
Игрок передаётся извне. Переходы между локациями инициируются через script/UI вызовы.
"""
import pygame
from typing import Dict, List, Optional, Tuple, Callable, Any

from core.world.map_loader import MapData
from core.world.tilemap import TileMap
from core.engine.camera import Camera
from core.entities.player import Player
from core.entities.npc import NPC, Enemy
from core.constants import SCREEN_WIDTH, SCREEN_HEIGHT
from core.utils.logger import get_sub_logger


class Trigger:
    """Зона-триггер, активирующаяся при пересечении с хитбоксом игрока."""

    def __init__(
            self,
            x: int, y: int, w: int, h: int,
            trigger_id: str,
            callback: Callable[[Player], None]
    ):
        self.rect = pygame.Rect(x, y, w, h)
        self.id = trigger_id
        self.callback = callback
        self.activated = False
        self._logger = get_sub_logger("world.trigger")

    def update(self, player: Player) -> None:
        if not self.activated and self.rect.colliderect(player.hitbox):
            self.activated = True
            self._logger.info(f"Триггер '{self.id}' активирован.")
            self.callback(player)


class Area:
    def __init__(
            self,
            player: Player,
            map_data: MapData,
            tile_surfaces: Dict[int, pygame.Surface]
    ):
        self.logger = get_sub_logger("world.area")
        self.player = player
        self.map_data = map_data
        self.tilemap = TileMap(map_data, tile_surfaces)

        # Камера привязана к размеру экрана и границам карты
        map_rect = pygame.Rect(0, 0, self.tilemap.width_px, self.tilemap.height_px)
        self.camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT, map_rect, lerp_speed=5.0)

        self.npcs: List[NPC] = []
        self.enemies: List[Enemy] = []
        self.triggers: List[Trigger] = []

        # Флаг ожидаемого перехода (заполняется через request_transition или триггер)
        self._pending_transition: Optional[Tuple[str, str]] = None  # (map_id, spawn_id)

    def load(self) -> None:
        """
        Инициализирует сущности локации на основе объектного слоя TMX.
        Вызывается один раз при создании Area.
        """
        spawn_x, spawn_y = self.tilemap.spawn_point

        # 1. Парсинг объектов карты
        for obj in self.map_data.map_objects:
            obj_type = obj.get("type", "")

            if obj_type == "npc":
                npc = NPC(
                    x=obj["x"], y=obj["y"], sprite=None,
                    name=obj.get("name", "NPC"),
                    dialog_id=obj.get("properties", {}).get("dialog_id", "default")
                )
                self.npcs.append(npc)

            elif obj_type == "enemy":
                enemy = Enemy(
                    x=obj["x"], y=obj["y"], sprite=None,
                    config_id=obj.get("config_id", "goblin"),
                    name=obj.get("name", "Enemy"),
                    patrol_points=[(obj["x"], obj["y"])]  # MVP: стоит на месте
                )
                self.enemies.append(enemy)

            elif obj_type == "trigger":
                props = obj.get("properties", {})
                trigger_cb = self._create_trigger_callback(props.get("action", "default"))
                self.triggers.append(Trigger(
                    x=obj["x"], y=obj["y"], w=obj["width"], h=obj["height"],
                    trigger_id=obj.get("name", "trigger"), callback=trigger_cb
                ))

        # 2. Размещение игрока
        self.player.x, self.player.y = spawn_x, spawn_y
        self.player.hitbox.topleft = (spawn_x, spawn_y)
        self.camera.rect.center = self.player.center

        self.logger.info(
            f"Локация загружена. NPC: {len(self.npcs)}, Враги: {len(self.enemies)}, "
            f"Триггеры: {len(self.triggers)}"
        )

    def update(self, dt: float) -> None:
        """Обновление камеры, сущностей и триггеров."""
        # 1. Камера плавно следует за игроком
        self.camera.update(self.player.hitbox, dt)

        # 2. Обновление AI NPC/Врагов
        for npc in self.npcs:
            npc.update(dt)
        for enemy in self.enemies:
            enemy.update(dt)

        # 3. Проверка триггеров
        for trigger in self.triggers:
            trigger.update(self.player)

    def draw(self, screen: pygame.Surface) -> None:
        """Отрисовка карты и всех сущностей с сортировкой по глубине."""
        self.tilemap.draw(screen, self.camera)

        # Сбор всех актёров для сортировки (Y-sort для 2D-глубины)
        actors = [self.player] + self.npcs + self.enemies
        actors.sort(key=lambda e: e.hitbox.bottom if hasattr(e, 'hitbox') else e.y)

        for actor in actors:
            actor.draw(screen, self.camera)

    def check_tile_collision(self, rect: pygame.Rect) -> bool:
        """Проверка пересечения заданного Rect с коллизионными тайлами карты."""
        return self.tilemap.is_collision(rect.left, rect.top, rect.width, rect.height)

    def request_transition(self, target_map_id: str, spawn_id: str = "spawn") -> None:
        """
        Вызывается из скрипта, диалога или UI для запроса перехода.
        ExploreState должен опрашивать get_pending_transition() и обрабатывать смену локации.
        """
        self._pending_transition = (target_map_id, spawn_id)
        self.logger.info(f"Запрошен переход: {target_map_id} (спавн: {spawn_id})")

    def get_pending_transition(self) -> Optional[Tuple[str, str]]:
        """Возвращает данные перехода и очищает флаг (вызывается один раз)."""
        if self._pending_transition:
            trans = self._pending_transition
            self._pending_transition = None
            return trans
        return None

    def _create_trigger_callback(self, action: str) -> Callable[[Player], None]:
        """Фабрика колбэков для триггеров (MVP-заглушки под расширение)."""

        def callback(player: Player):
            self.logger.debug(f"Триггер действие '{action}' выполнено для {player.name}.")
            if action == "auto_transition":
                # Пример: автоматический переход при входе (можно расширить)
                pass

        return callback