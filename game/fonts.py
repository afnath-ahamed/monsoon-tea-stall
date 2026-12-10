"""Resolve optional font files before creating the UI."""

import logging

import pygame


def resolve_font(path):
    if path is not None:
        try:
            font = pygame.font.Font(str(path), 16)
            # Some invalid files fail only when SDL renders the first glyph.
            font.render("Aa", True, "white")
        except (OSError, pygame.error):
            logging.getLogger(__name__).warning("Could not load font %s. Using the default font.", path)
            return None
    return path
