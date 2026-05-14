# core/combat/turn_queue.py
"""
Динамическая очередь ходов на основе приоритетной кучи (heapq).
Обновляется после каждого завершённого хода. Поддерживает модификаторы
(пропуск хода, доп. ход, дебаффы скорости) и детерминированное разрешение ничьих.
"""
import heapq
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set
from core.constants import BATTLE_INIT_DIVISOR
from core.utils.logger import get_sub_logger


@dataclass
class TurnModifiers:
    """Временные эффекты, влияющие на порядок ходов."""
    skip_next: bool = False
    extra_turn: bool = False
    initiative_bonus: float = 0.0
    speed_multiplier: float = 1.0  # >1.0 ускорение, <1.0 замедление


class TurnQueue:
    def __init__(self):
        self.logger = get_sub_logger("combat.turn_queue")

        # Приоритетная куча: (отрицательная_инициатива, -DEX, -WIT, счётчик, actor_id, actor)
        self._heap: List[tuple] = []
        self._modifiers: Dict[int, TurnModifiers] = {}
        self._counter: int = 0

        # Для ленивого удаления умерших/удалённых сущностей
        self._removed_ids: Set[int] = set()

        self.logger.debug("TurnQueue инициализирован.")

    def add_actor(self, actor: Any) -> None:
        """Добавляет сущность в очередь и рассчитывает начальную инициативу."""
        actor_id = id(actor)
        self._modifiers[actor_id] = TurnModifiers()

        init_score = self._calculate_initiative(actor)
        # heapq - минимальная куча. Для получения максимального приоритета используем отрицательные значения.
        # При равенстве инициативы: выше DEX -> выше приоритет (поэтому -DEX), затем -WIT.
        entry = (-init_score, -actor.stats.DEX, -actor.stats.WIT, self._counter, actor_id, actor)
        heapq.heappush(self._heap, entry)
        self._counter += 1
        self.logger.debug(f"Добавлен в очередь: {actor.name} (Init: {init_score:.2f})")

    def get_next_actor(self) -> Optional[Any]:
        """
        Возвращает следующую сущность для хода.
        Пропускает удалённые, мёртвые или помеченные на пропуск.
        """
        while self._heap:
            _, _, _, _, actor_id, actor = heapq.heappop(self._heap)

            # Ленивое удаление
            if actor_id in self._removed_ids:
                self._removed_ids.discard(actor_id)
                continue
            if actor.current_hp <= 0 or not getattr(actor, "is_active", False):
                self._modifiers.pop(actor_id, None)
                continue

            mods = self._modifiers.get(actor_id)
            if mods and mods.skip_next:
                mods.skip_next = False
                self.logger.debug(f"{actor.name} пропускает ход (эффект).")
                continue

            return actor

        return None

    def end_turn(self, actor: Any) -> None:
        """
        Завершает ход сущности. Применяет модификаторы и возвращает в очередь
        для следующего цикла с пересчётом инициативы.
        """
        actor_id = id(actor)
        if actor_id not in self._modifiers:
            return

        mods = self._modifiers[actor_id]

        if mods.extra_turn:
            mods.extra_turn = False
            self.logger.debug(f"{actor.name} получает дополнительный ход!")
            # Возвращаем в кучу с тем же приоритетом
            init_score = self._calculate_initiative(actor)
            entry = (-init_score, -actor.stats.DEX, -actor.stats.WIT, self._counter, actor_id, actor)
            heapq.heappush(self._heap, entry)
            self._counter += 1
        else:
            # Стандартное завершение: удаляем текущие модификаторы и не возвращаем
            # (сущность будет добавлена обратно при старте нового раунда или через внешнюю логику)
            self._modifiers.pop(actor_id, None)

    def apply_modifier(self, actor: Any, skip: bool = False, extra: bool = False,
                       init_bonus: float = 0.0, speed_mult: float = 1.0) -> None:
        """Применяет временные эффекты к сущности в очереди."""
        actor_id = id(actor)
        if actor_id not in self._modifiers:
            self._modifiers[actor_id] = TurnModifiers()

        mods = self._modifiers[actor_id]
        if skip: mods.skip_next = True
        if extra: mods.extra_turn = True
        mods.initiative_bonus += init_bonus
        mods.speed_multiplier *= speed_mult
        self.logger.debug(
            f"Модификатор применён к {actor.name}: skip={skip}, extra={extra}, init_bonus={init_bonus:.1f}")

    def remove_actor(self, actor: Any) -> None:
        """Безопасно помечает сущность на удаление (ленивое удаление при следующем pop)."""
        self._removed_ids.add(id(actor))
        self._modifiers.pop(id(actor), None)
        self.logger.debug(f"{actor.name} помечен на удаление из очереди.")

    def _calculate_initiative(self, actor: Any) -> float:
        """Расчёт базовой инициативы с учётом статов, модификаторов и рандомного разброса."""
        mods = self._modifiers.get(id(actor), TurnModifiers())

        base_init = (actor.stats.DEX * mods.speed_multiplier) / BATTLE_INIT_DIVISOR
        bonus = mods.initiative_bonus
        jitter = random.uniform(-0.1, 0.1)  # Разброс ±0.1 для предотвращения жёстких паттернов

        return max(0.1, base_init + bonus + jitter)  # Минимальный порог > 0

    @property
    def size(self) -> int:
        """Количество активных участников в очереди (без учёта удалённых)."""
        return len(self._heap) - len(self._removed_ids)