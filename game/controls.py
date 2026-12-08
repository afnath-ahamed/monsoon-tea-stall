"""Action definitions and the keyboard bindings shared by game screens."""

from dataclasses import dataclass

import pygame


@dataclass(frozen=True)
class ControlAction:
    label: str
    primary: int
    alternate: int | None = None
    fallback: tuple[int, ...] = ()


MENU_ACTIONS = {
    "up": ControlAction("Navigate Up", pygame.K_UP),
    "down": ControlAction("Navigate Down", pygame.K_DOWN),
    "left": ControlAction("Previous Value", pygame.K_LEFT),
    "right": ControlAction("Next Value", pygame.K_RIGHT),
    "confirm": ControlAction("Confirm", pygame.K_RETURN, pygame.K_SPACE,
                             (pygame.K_RETURN, pygame.K_KP_ENTER)),
    "back": ControlAction("Back / Cancel", pygame.K_ESCAPE, fallback=(pygame.K_ESCAPE,)),
}
ACTION_INDEX = {action: index for index, action in enumerate(MENU_ACTIONS)}
LOCKED_KEYS = {
    pygame.K_UNKNOWN, pygame.K_ESCAPE, pygame.K_TAB, pygame.K_RETURN, pygame.K_KP_ENTER,
    pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
    pygame.K_LALT, pygame.K_RALT, pygame.K_LGUI, pygame.K_RGUI,
    pygame.K_DELETE, pygame.K_BACKSPACE,
}
DEFAULT_PAIRS = tuple((action.primary, action.alternate) for action in MENU_ACTIONS.values())


def assignable(key):
    return (type(key) is int and 0 < key <= 0x7fffffff and key not in LOCKED_KEYS
            and bool(pygame.key.name(key)))


def key_label(key):
    if key is None:
        return "Unassigned"
    if key == pygame.K_RETURN:
        return "Enter"
    if key == pygame.K_ESCAPE:
        return "Esc"
    return pygame.key.name(key).title()


@dataclass(frozen=True)
class Bindings:
    pairs: tuple[tuple[int | None, int | None], ...] = DEFAULT_PAIRS

    def pair(self, action):
        return self.pairs[ACTION_INDEX[action]]

    def key(self, slot):
        action, index = slot
        return self.pair(action)[index]

    def matches(self, action, key):
        return key in self.pair(action) or key in MENU_ACTIONS[action].fallback

    def owner(self, key):
        for action, pair in zip(MENU_ACTIONS, self.pairs):
            if key in pair:
                return action, pair.index(key)
        return None

    def set_key(self, slot, key):
        action, index = slot
        pairs = list(self.pairs)
        pair = list(self.pair(action))
        pair[index] = key
        pairs[ACTION_INDEX[action]] = tuple(pair)
        return Bindings(tuple(pairs))

    def can_clear(self, slot):
        action, index = slot
        return self.pair(action)[1 - index] is not None or bool(MENU_ACTIONS[action].fallback)

    def to_saved(self):
        return dict(zip(MENU_ACTIONS, self.pairs))


def load_bindings(saved, defaults):
    if not isinstance(saved, dict):
        return defaults
    bindings = defaults
    for action, definition in MENU_ACTIONS.items():
        value = saved.get(action, defaults.pair(action))
        if type(value) is int:
            value = (value, defaults.pair(action)[1])
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            return defaults
        if not any(key is not None for key in value) and not definition.fallback:
            return defaults
        for index, key in enumerate(value):
            if key is not None and (type(key) is not int
                                    or not (assignable(key) or key in definition.fallback)):
                return defaults
            bindings = bindings.set_key((action, index), key)
    assigned = [key for pair in bindings.pairs for key in pair if key is not None]
    return bindings if len(assigned) == len(set(assigned)) else defaults
