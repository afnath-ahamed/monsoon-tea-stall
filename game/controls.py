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
    "up": ControlAction("Navigate Up", pygame.K_UP, pygame.K_w),
    "down": ControlAction("Navigate Down", pygame.K_DOWN, pygame.K_s),
    "left": ControlAction("Previous Value", pygame.K_LEFT, pygame.K_a),
    "right": ControlAction("Next Value", pygame.K_RIGHT, pygame.K_d),
    "confirm": ControlAction("Confirm", pygame.K_RETURN, pygame.K_SPACE,
                             (pygame.K_RETURN, pygame.K_KP_ENTER)),
    "back": ControlAction("Back / Cancel", pygame.K_ESCAPE, fallback=(pygame.K_ESCAPE,)),
}
NAVIGATION_ACTIONS = ("up", "down", "left", "right")
BINDINGS_VERSION = 2
ACTION_INDEX = {action: index for index, action in enumerate(MENU_ACTIONS)}
LOCKED_KEYS = {
    pygame.K_UNKNOWN, pygame.K_ESCAPE, pygame.K_TAB, pygame.K_RETURN, pygame.K_KP_ENTER,
    pygame.K_LSHIFT, pygame.K_RSHIFT, pygame.K_LCTRL, pygame.K_RCTRL,
    pygame.K_LALT, pygame.K_RALT, pygame.K_LGUI, pygame.K_RGUI,
    pygame.K_DELETE, pygame.K_BACKSPACE, pygame.K_PRINTSCREEN,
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


def load_bindings(saved, defaults, *, legacy=False):
    if not isinstance(saved, dict):
        return defaults
    baseline = defaults
    if legacy:
        for action in NAVIGATION_ACTIONS:
            baseline = baseline.set_key((action, 1), None)
    bindings = baseline
    for action, definition in MENU_ACTIONS.items():
        value = saved.get(action, baseline.pair(action))
        if type(value) is int:
            value = (value, baseline.pair(action)[1])
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            return defaults
        for index, key in enumerate(value):
            if key == pygame.K_PRINTSCREEN:
                key = None
            if key is not None and (type(key) is not int
                                    or not (assignable(key) or key in definition.fallback)):
                return defaults
            bindings = bindings.set_key((action, index), key)
    assigned = [key for pair in bindings.pairs for key in pair if key is not None]
    if len(assigned) != len(set(assigned)):
        return defaults

    # Repair a removed system key without discarding other valid custom bindings.
    safe_keys = tuple(key for action in NAVIGATION_ACTIONS for key in defaults.pair(action))
    safe_keys += (pygame.K_HOME, pygame.K_END, pygame.K_PAGEUP, pygame.K_PAGEDOWN)
    for action in NAVIGATION_ACTIONS:
        if bindings.pair(action) == (None, None):
            replacement = next(
                (key for key in (*defaults.pair(action), *safe_keys)
                 if key is not None and bindings.owner(key) is None),
                None,
            )
            if replacement is None:
                return defaults
            bindings = bindings.set_key((action, 0), replacement)

    if legacy:
        for action in NAVIGATION_ACTIONS:
            alternate = defaults.pair(action)[1]
            if (alternate is not None and bindings.pair(action) == baseline.pair(action)
                    and bindings.owner(alternate) is None):
                bindings = bindings.set_key((action, 1), alternate)
    return bindings
