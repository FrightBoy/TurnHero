# core/combat/actions.py
"""
Система боевых действий (Actions).
Базовый абстрактный класс и конкретные реализации: Attack, Defend, UseItem, Skill.
Каждое действие валидируется ДО выполнения и возвращает структурированный результат для UI/анимаций.
"""
import random
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, TYPE_CHECKING

from core.utils.logger import get_sub_logger
from core.constants import COLOR_DAMAGE, COLOR_HEAL, COLOR_MISS, COLOR_CRIT

if TYPE_CHECKING:
    from core.entities.player import Player
    from core.entities.npc import Enemy
    from core.combat.battle_manager import BattleManager

# Типизированный словарь результата действия
ActionResult = Dict[str, Any]


class BaseAction(ABC):
    """Абстрактный базовый класс для всех боевых действий."""
    def __init__(self, name: str, mp_cost: int = 0, cooldown_turns: int = 0):
        self.name = name
        self.mp_cost = mp_cost
        self.cooldown_turns = cooldown_turns
        self.logger = get_sub_logger(f"combat.actions.{name.lower()}")
        self._current_cooldown: int = 0

    @abstractmethod
    def is_valid(self, source, target: Optional[Any], battle_manager: "BattleManager") -> bool:
        """Проверяет возможность выполнения действия до его запуска."""
        pass

    @abstractmethod
    def execute(self, source, target: Optional[Any], battle_manager: "BattleManager") -> ActionResult:
        """Выполняет действие, изменяет состояние боя и возвращает структурированный результат."""
        pass

    def tick_cooldown(self) -> None:
        """Вызывается в конце хода для уменьшения кулдауна."""
        if self._current_cooldown > 0:
            self._current_cooldown -= 1


class AttackAction(BaseAction):
    """Базовая физическая атака."""
    def __init__(self):
        super().__init__(name="Attack", mp_cost=0)

    def is_valid(self, source, target: Optional["Enemy"], battle_manager: "BattleManager") -> bool:
        if not target or target.current_hp <= 0:
            return False
        return source.current_hp > 0

    def execute(self, source, target: "Enemy", battle_manager: "BattleManager") -> ActionResult:
        # 1. Проверка попадания (Accuracy vs Evasion)
        hit_chance = max(5.0, source.stats.P_ACC - target.stats.EVASION)
        if random.random() > (hit_chance / 100.0):
            return {
                "type": "miss", "value": 0, "crit": False,
                "log_msg": f"⚔️ {source.name} промахивается по {target.name}!",
                "color": COLOR_MISS, "success": True
            }

        # 2. Расчет урона
        base_dmg = max(1.0, source.stats.P_ATK - target.stats.P_DEF)
        is_crit = random.random() < (source.stats.P_CRIT / 100.0)
        final_dmg = base_dmg * (1.5 if is_crit else 1.0)
        actual_dmg = target.take_damage(final_dmg, is_magic=False)

        log_msg = f"⚔️ {source.name} наносит {int(actual_dmg)} урона {target.name}!"
        if is_crit:
            log_msg += " 💥 КРИТ!"

        return {
            "type": "damage", "value": actual_dmg, "crit": is_crit,
            "log_msg": log_msg, "color": COLOR_CRIT if is_crit else COLOR_DAMAGE,
            "success": True
        }


class DefendAction(BaseAction):
    """Защитная стойка (снижает входящий урон на следующий ход)."""
    def __init__(self):
        super().__init__(name="Defend")

    def is_valid(self, source, target: Optional[Any], battle_manager: "BattleManager") -> bool:
        return source.current_hp > 0

    def execute(self, source, target: Optional[Any], battle_manager: "BattleManager") -> ActionResult:
        # Применяем временный модификатор через TurnQueue или флаг в BM
        battle_manager.turn_queue.apply_modifier(source, init_bonus=2.0, speed_mult=1.0)
        source.is_defending = True  # Флаг для обработки в damage_calc.py

        return {
            "type": "defend", "value": 0, "crit": False,
            "log_msg": f"🛡️ {source.name} принимает защитную стойку.",
            "color": (100, 200, 255), "success": True
        }


class UseItemAction(BaseAction):
    """Использование предмета из инвентаря."""
    def __init__(self, item_id: str):
        super().__init__(name=f"Use {item_id}", mp_cost=0)
        self.item_id = item_id

    def is_valid(self, source, target: Optional[Any], battle_manager: "BattleManager") -> bool:
        # Заглушка: проверяем наличие предмета в контексте боя/инвентаре
        has_item = battle_manager.inventory.get(self.item_id, 0) > 0
        return source.current_hp > 0 and has_item

    def execute(self, source, target: Optional[Any], battle_manager: "BattleManager") -> ActionResult:
        # Списание предмета
        battle_manager.inventory[self.item_id] -= 1
        if battle_manager.inventory[self.item_id] <= 0:
            del battle_manager.inventory[self.item_id]

        heal_amount = 30  # Позже вынесется в config/items.json
        healed = source.heal(heal_amount)

        return {
            "type": "heal", "value": healed, "crit": False,
            "log_msg": f"🧪 {source.name} использует зелье и восстанавливает {healed} HP.",
            "color": COLOR_HEAL, "success": True
        }


class SkillAction(BaseAction):
    """Магическое умение с расходом MP и кулдауном."""
    def __init__(self, skill_id: str, mp_cost: int, cooldown_turns: int = 0):
        super().__init__(name=skill_id, mp_cost=mp_cost, cooldown_turns=cooldown_turns)

    def is_valid(self, source, target: Optional[Any], battle_manager: "BattleManager") -> bool:
        if not target or target.current_hp <= 0:
            return False
        if source.current_mp < self.mp_cost:
            return False
        if self._current_cooldown > 0:
            return False
        return source.current_hp > 0

    def execute(self, source, target: "Enemy", battle_manager: "BattleManager") -> ActionResult:
        source.spend_mp(self.mp_cost)
        self._current_cooldown = self.cooldown_turns

        # Магическая атака
        hit_chance = max(5.0, source.stats.M_ACC - target.stats.M_DEF * 0.5)
        if random.random() > (hit_chance / 100.0):
            return {
                "type": "miss", "value": 0, "crit": False,
                "log_msg": f"✨ {source.name} заклинание рассеивается!",
                "color": COLOR_MISS, "success": True
            }

        base_dmg = max(1.0, source.stats.M_ATK - target.stats.M_DEF)
        is_crit = random.random() < (source.stats.M_CRIT / 100.0)
        final_dmg = base_dmg * (1.75 if is_crit else 1.0)  # Магия критует сильнее
        actual_dmg = target.take_damage(final_dmg, is_magic=True)

        log_msg = f"✨ {source.name} кастует {self.name} на {int(actual_dmg)} урона!"
        if is_crit:
            log_msg += " 💥 МАГ. КРИТ!"

        return {
            "type": "magic_damage", "value": actual_dmg, "crit": is_crit,
            "log_msg": log_msg, "color": COLOR_CRIT if is_crit else COLOR_DAMAGE,
            "success": True
        }