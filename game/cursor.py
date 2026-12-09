"""Install the café's cream and amber pointer."""

import pygame


def install_cursor():
    # Draw at four times the final size for smooth edges on the native cursor.
    scale = 4
    image = pygame.Surface((32 * scale, 32 * scale), pygame.SRCALPHA)
    outline = ((2, 2), (4, 26), (10, 20), (16, 29), (21, 26), (15, 17), (25, 16))
    face = ((5, 7), (6, 21), (10, 17), (17, 26), (18, 25), (11, 15), (19, 14))
    accent = ((11, 17), (17, 26), (18, 25), (13, 18))
    for color, points in (("#321223", outline), ("#fff4dc", face), ("#f2ae50", accent)):
        pygame.draw.polygon(image, color, [(x * scale, y * scale) for x, y in points])
    pointer = pygame.transform.smoothscale(image, (32, 32))
    try:
        pygame.mouse.set_cursor(pygame.cursors.Cursor((2, 2), pointer))
    except pygame.error:
        # Backends without color cursor support retain their system pointer.
        pass
