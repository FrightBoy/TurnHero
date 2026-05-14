# core/combat/battle_manager.py
"""
Контроллер пошагового боя (Battle Manager).
Изолирует боевые расчёты от состояния мира, управляет фазами, очередью ходов
и возвращает результаты (XP, золото, дроп) при победе.
"""
import copy
import random
import logging
from enum import Enum
from typing import List, Dict, Optional, Any
import pygame

from core.constants import BATTLE_INIT_DIVISOR
from core.utils.logger import get_sub_logger
from core.entities.player import Player
from core.entities.npc import Enemy


class BattlePhase(Enum):
    """Этапы боевого цикла."""
    INIT = "init"
    PLAYER_INPUT = "player_input"
    EXECUTE = "execute"
    ENEMY_TURN = "enemy_turn"
    CHECK_END = "check_end"
    VICTORY = "victory"
    DEFEAT = "defeat"


class BattleManager:
    def __init__(self, player: Player, enemies: List[Enemy]):
        self.logger = get_sub_logger("combat.manager")

        # ─────────────────────────────────────────────────────────────
        # 🛡️ ИЗОЛЯЦИЯ СОСТОЯНИЯ: безопасное клонирование боевых данных
        # (Избегаем copy.deepcopy, так как pygame.Surface не поддерживает pickle)
        # ─────────────────────────────────────────────────────────────
        self.player: Player = self._clone_unit(player)
        self.enemies: List[Enemy] = [self._clone_unit(e) for e in enemies]

        self.phase: BattlePhase = BattlePhase.INIT
        self.turn_queue: List[Player | Enemy] = []
        self.current_actor: Optional[Player | Enemy] = None

        self.pending_action: Optional[Dict[str, Any]] = None
        self.battle_log: List[str] = []
        self._action_delay: float = 0.0
        self._combat_round: int = 0

        self.logger.info(
            f"Бой инициирован: Игрок vs {len(self.enemies)} врагов. "
            f"Состояния изолированы."
        )

    def start(self) -> None:
        """Запуск боя: расчёт инициативы, формирование очереди, старт цикла."""
        if self.phase != BattlePhase.INIT:
            return
        self._calculate_initiative()
        self.phase = BattlePhase.PLAYER_INPUT
        self.battle_log.append("⚔️ Бой начался!")
        self.logger.info("Очередь ходов сформирована. Ожидание ввода игрока.")

    def handle_events(self, events: List[pygame.event.Event]) -> None:
        """Делегирование событий UI боя. В MVP вызывается из BattleState."""
        if self.phase != BattlePhase.PLAYER_INPUT:
            return
        # Здесь будет интеграция с BattleUI для перехвата кликов по кнопкам
        # Пример: if event.type == pygame.MOUSEBUTTONDOWN: UI.handle(event)

    def update(self, dt: float) -> None:
        """Основной тик боевой логики."""
        if self.phase == BattlePhase.INIT:
            self.start()
        elif self.phase == BattlePhase.EXECUTE:
            self._action_delay -= dt
            if self._action_delay <= 0.0:
                self.phase = BattlePhase.CHECK_END
        elif self.phase == BattlePhase.ENEMY_TURN:
            self._process_enemy_turn(dt)
        elif self.phase == BattlePhase.CHECK_END:
            self._check_end_condition()
        # Фазы VICTORY / DEFEAT ожидают подтверждения от UI/ExploreState

    def set_player_action(self, action_type: str, target: Optional[Enemy] = None, value: float = 0.0) -> None:
        """
        Вызывается из BattleUI когда игрок подтвердил действие.
        action_type: 'attack', 'defend', 'skill', 'item'
        """
        if self.phase != BattlePhase.PLAYER_INPUT:
            return
        self.pending_action = {"type": action_type, "target": target, "value": value}
        self.phase = BattlePhase.EXECUTE
        self._action_delay = 1.0  # Задержка для визуализации/чтения лога
        self._resolve_action()

    def _resolve_action(self) -> None:
        """Применяет выбранное действие к цели."""
        if not self.pending_action or not self.current_actor:
            self.phase = BattlePhase.PLAYER_INPUT
            return

        action = self.pending_action
        actor = self.current_actor
        target = action.get("target")
        msg = ""

        if action["type"] == "attack":
            if target and target.current_hp > 0:
                dmg = max(1.0, actor.stats.P_ATK - target.stats.P_DEF)
                target.take_damage(dmg, is_magic=False)
                msg = f"⚔️ {actor.name} наносит {int(dmg)} физ. урона {target.name}!"
            else:
                msg = f"⚔️ {actor.name} атакует в пустоту."
        elif action["type"] == "defend":
            msg = f"🛡️ {actor.name} принимает защитную стойку."
        elif action["type"] == "heal":
            healed = actor.heal(int(action.get("value", 20)))
            msg = f"💚 {actor.name} восстанавливает {healed} HP."
        else:
            msg = f"❓ {actor.name} выполняет неизвестное действие."

        self.battle_log.append(msg)
        self.logger.info(msg)
        self.pending_action = None

    def _process_enemy_turn(self, dt: float) -> None:
        """Простая AI-логика для MVP: враги атакуют игрока по очереди."""
        alive_enemies = [e for e in self.enemies if e.current_hp > 0]
        if not alive_enemies:
            self.phase = BattlePhase.CHECK_END
            return

        for enemy in alive_enemies:
            dmg = max(1.0, enemy.stats.P_ATK - self.player.stats.P_DEF)
            self.player.take_damage(dmg, is_magic=False)
            self.battle_log.append(f"👹 {enemy.name} атакует игрока на {int(dmg)} урона!")

        self.phase = BattlePhase.CHECK_END

    def _check_end_condition(self) -> None:
        """Проверка условий победы/поражения."""
        if self.player.current_hp <= 0:
            self.phase = BattlePhase.DEFEAT
            self.battle_log.append("💀 Игрок повержен...")
            self.logger.warning("Бой проигран.")
        elif all(e.current_hp <= 0 for e in self.enemies):
            self.phase = BattlePhase.VICTORY
            self.battle_log.append("🏆 Все враги повержены!")
            self.logger.info("Бой выигран.")
        else:
            self._next_turn()

    def _next_turn(self) -> None:
        """Передача хода следующему живому участнику в очереди."""
        self._combat_round += 1
        # Пересчёт очереди (если инициатива меняется от баффов/дебаффов)
        self.turn_queue = sorted(self.turn_queue, key=lambda u: getattr(u, 'initiative_score', 0), reverse=True)

        for unit in self.turn_queue:
            if unit.current_hp > 0:
                self.current_actor = unit
                if unit == self.player:
                    self.phase = BattlePhase.PLAYER_INPUT
                else:
                    self.phase = BattlePhase.ENEMY_TURN
                return

    def get_rewards(self) -> Dict[str, Any]:
        """Формирует награду за победу. Данные позже вынесутся в config/enemies.json."""
        if self.phase != BattlePhase.VICTORY:
            return {"xp": 0, "gold": 0, "drops": []}

        base_xp = sum(e.stats.STR + e.stats.CON for e in self.enemies) * 10
        drops = ["health_potion"] if random.random() > 0.7 else []

        return {
            "xp": base_xp,
            "gold": len(self.enemies) * random.randint(5, 15),
            "drops": drops
        }

    @staticmethod
    def _clone_unit(unit: Player | Enemy) -> Player | Enemy:
        """
        Безопасно копирует только боевые поля, избегая проблем с pygame.Surface.
        Возвращает независимую копию, пригодную для расчётов.
        """
        clone = copy.copy(unit)
        clone.stats = copy.deepcopy(unit.stats)  # dataclass поддерживает deepcopy
        clone.current_hp = unit.current_hp
        clone.current_mp = unit.current_mp
        clone.initiative_score = 0.0
        clone.hitbox = unit.hitbox.copy()
        clone.is_active = True
        clone.is_in_combat = True
        return clone