# core/engine/state_machine.py
"""
Менеджер состояний (State Machine) с поддержкой стека.
Позволяет переключаться между состояниями (Menu, Explore, Battle)
и накладывать прозрачные оверлеи (Pause, Dialog) поверх активного состояния.
"""
import pygame
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Type, Any, Optional

@dataclass
class StateContext:
    """
    Контекст, передаваемый каждому состоянию.
    Содержит только необходимые части Game, чтобы избежать жесткой связности.
    """
    screen: pygame.Surface
    resource_manager: Any  # Экземпляр ResourceManager
    logger: logging.Logger
    debug_flags: dict      # {"fps": bool, "hitboxes": bool}
    state_machine: "StateManager"  # Ссылка на себя для push/pop/switch изнутри состояний


class BaseState(ABC):
    """Абстрактный базовый класс для всех игровых состояний."""
    def __init__(self, context: StateContext):
        self.context = context
        self.logger = context.logger
        self.active: bool = False

    @abstractmethod
    def enter(self) -> None:
        """Вызывается при активации состояния. Инициализация UI, загрузка локальных ресурсов."""
        pass

    @abstractmethod
    def exit(self) -> None:
        """Вызывается при деактивации состояния. Очистка UI, сохранение промежуточных данных."""
        pass

    @abstractmethod
    def handle_events(self, events: List[pygame.event.Event]) -> None:
        """Обработка ввода, специфичного для данного состояния."""
        pass

    @abstractmethod
    def update(self, dt: float) -> None:
        """Логика состояния. dt — время между кадрами в секундах."""
        pass

    @abstractmethod
    def draw(self, screen: pygame.Surface) -> None:
        """Отрисовка слоя состояния. Для оверлеев должна поддерживать прозрачность."""
        pass


class StateManager:
    """Управление стеком состояний и их жизненным циклом."""
    def __init__(self, context: StateContext):
        self.context = context
        self.logger = context.logger
        self._registry: Dict[str, Type[BaseState]] = {}  # Ключ -> Класс состояния
        self._stack: List[BaseState] = []                # Активный стек

    def register(self, state_id: str, state_cls: Type[BaseState]) -> None:
        """Регистрирует класс состояния под заданным ID."""
        self._registry[state_id] = state_cls
        self.logger.debug(f"Состояние '{state_id}' зарегистрировано.")

    def start(self, initial_state_id: str = "MENU") -> None:
        """Запуск машины состояний с начального состояния."""
        self.push(initial_state_id)
        self.logger.info(f"State Manager запущен. Начальное состояние: {initial_state_id}")

    def push(self, state_id: str) -> None:
        """
        Добавляет состояние в стек. Не вызывает exit() у предыдущего.
        Идеально для оверлеев: Pause поверх Explore, Dialog поверх Battle.
        """
        if state_id not in self._registry:
            self.logger.error(f"Состояние '{state_id}' не зарегистрировано.")
            return

        new_state = self._registry[state_id](self.context)
        self._stack.append(new_state)
        new_state.enter()
        self.logger.info(f"Push -> {state_id}")

    def pop(self) -> None:
        """
        Удаляет верхнее состояние и возвращает управление предыдущему.
        Вызывает exit() у удаленного и enter() у нового активного.
        """
        if len(self._stack) < 2:
            self.logger.warning("Попытка pop на последнем состоянии. Пропускаю.")
            return

        old_state = self._stack.pop()
        old_state.exit()
        self.logger.info(f"Pop <- {old_state.__class__.__name__}")

        # Возвращаем управление нижнему состоянию
        self._stack[-1].enter()

    def switch(self, state_id: str) -> None:
        """
        Полная замена верхнего состояния. Вызывает exit() у текущего.
        Используется для глобальных переходов: Menu -> Explore, Explore -> Battle.
        """
        if not self._stack:
            self.push(state_id)
            return

        old_state = self._stack.pop()
        old_state.exit()

        new_state = self._registry[state_id](self.context)
        self._stack.append(new_state)
        new_state.enter()
        self.logger.info(f"Switch -> {state_id}")

    def handle_events(self, events: List[pygame.event.Event]) -> None:
        """Делегирует события только активному (верхнему) состоянию."""
        if self._stack:
            self._stack[-1].handle_events(events)

    def update(self, dt: float) -> None:
        """Обновляет логику только активного состояния."""
        if self._stack:
            self._stack[-1].update(dt)

    def draw(self, screen: pygame.Surface) -> None:
        """
        Отрисовывает весь стек.
        Позволяет нижним состояниям оставаться видимыми под полупрозрачными оверлеями.
        """
        for state in self._stack:
            state.draw(screen)

    def cleanup(self) -> None:
        """Корректное завершение всех состояний и очистка реестра."""
        while self._stack:
            self._stack.pop().exit()
        self._registry.clear()
        self.logger.info("State Manager очищен.")