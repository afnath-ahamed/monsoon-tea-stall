"""Draw the static café preview in panel-relative coordinates."""

import logging
from random import Random

import pygame

from ..artwork import ArtworkError, load_artwork
from ..config import ASSET_ROOT
from ..economy import (
    CERAMIC_CUP,
    COUNTER_REPAIR,
    EARNING_POP_TIME,
    GARDEN_STOOL,
    MAPLEWOOD_SIGN,
    MOKA_POT,
    PAPER_LANTERN,
    TIP_BOUNCE,
    TIP_FLIGHT,
)
from .falling_leaves import FallingLeaves
from ..fonts import resolve_font


TITLE_FONT = ASSET_ROOT / "fonts" / "Fredoka-Bold.ttf"
TITLE_COLOR = "#2e1524"


UPGRADES = (
    (COUNTER_REPAIR.name, f"Profit +¥{COUNTER_REPAIR.profit_bonus}", COUNTER_REPAIR.cost),
    (MAPLEWOOD_SIGN.name, f"Profit +¥{MAPLEWOOD_SIGN.profit_bonus}", MAPLEWOOD_SIGN.cost),
    (PAPER_LANTERN.name, f"Tip chance +{PAPER_LANTERN.tip_bonus:.0%}", PAPER_LANTERN.cost),
    (GARDEN_STOOL.name, f"Profit +¥{GARDEN_STOOL.profit_bonus}", GARDEN_STOOL.cost),
    (MOKA_POT.name, f"Profit +¥{MOKA_POT.profit_bonus} · Tip +¥{MOKA_POT.tip_value_bonus}", MOKA_POT.cost),
    (CERAMIC_CUP.name, f"Profit +¥{CERAMIC_CUP.profit_bonus} · Tip +¥{CERAMIC_CUP.tip_value_bonus}", CERAMIC_CUP.cost),
)


def foreground_mask(backdrop):
    """Trace the foreground scallops on the logical café backdrop."""
    silhouette = pygame.Surface(backdrop.get_size(), pygame.SRCALPHA)
    # The foreground outline lies in this band. Limit the trace depth where
    # its dark stroke meets a dark vertical line in the scenery behind it.
    for x in range(backdrop.get_width()):
        bottom = next((y for y in range(501, 438, -1) if backdrop.get_at((x, y)).r < 49), 501)
        edge = bottom
        while edge > max(439, bottom - 10) and backdrop.get_at((x, edge - 1)).r < 49:
            edge -= 1
        pygame.draw.line(silhouette, "white", (x, edge), (x, backdrop.get_height() - 1))
    return pygame.mask.from_surface(silhouette)


def draw_dash_line(surface, color, start, end):
    start = pygame.Vector2(start)
    direction = pygame.Vector2(end) - start
    length = round(direction.length())
    step = direction / length
    for offset in range(0, length, 15):
        pygame.draw.line(surface, color, start + step * offset,
                         start + step * min(offset + 7, length), width=3)


def load_scene_artwork(filename, width):
    image = load_artwork(filename)
    bounds = image.get_bounding_rect(min_alpha=24)
    if not bounds.width or not bounds.height:
        raise ArtworkError(f"assets/{filename} has no visible pixels.")
    artwork = image.subsurface(bounds)
    height = max(1, round(width * artwork.get_height() / artwork.get_width()))
    return pygame.transform.smoothscale(artwork, (width, height))


def load_upgrade_artwork(filename, width, fallback_height, label=None):
    try:
        return load_scene_artwork(filename, width)
    except (OSError, pygame.error, ValueError):
        logging.getLogger(__name__).warning("Using placeholder for upgrade artwork %s", filename, exc_info=True)
    artwork = pygame.Surface((width, fallback_height), pygame.SRCALPHA)
    box = artwork.get_rect()
    pygame.draw.rect(artwork, "#ffbe55", box, border_radius=5)
    pygame.draw.rect(artwork, "#301621", box, width=2, border_radius=5)
    if label:
        font = pygame.font.Font(None, 14)
        text = font.render(label, True, "#301621")
        artwork.blit(text, text.get_rect(center=box.center))
    return artwork


def place_barista(stall):
    """Keep the cat and paws visible over the stall's own counter."""
    artwork = load_artwork("cafe/scene/cafe-cat-barista.png")
    if artwork.get_width() < 1160 or artwork.get_height() < 1134:
        raise ArtworkError("assets/cafe/scene/cafe-cat-barista.png is too small for the barista animation.")
    counter_y = 1080
    crop = pygame.Rect(210, 376, 950, 758)
    cat = pygame.Surface(crop.size, pygame.SRCALPHA)
    cat.blit(artwork, (0, 0), (crop.x, crop.y, crop.width, counter_y - crop.y))

    # Below the sprite's counter line, keep only the dark pixels of the paws.
    for left, right in ((250, 463), (787, 995)):
        for y in range(counter_y, crop.bottom):
            for x in range(left, right):
                pixel = artwork.get_at((x, y))
                if pixel.r < 110 and pixel.g < 45:
                    cat.set_at((x - crop.x, y - crop.y), pixel)

    scale = stall.width * 0.40 / 800
    size = (round(crop.width * scale), round(crop.height * scale))
    mask = pygame.mask.from_surface(cat, 1)
    marks = pygame.mask.Mask(cat.get_size())
    for point in ((1061, 642), (1106, 713), (1092, 793)):
        marks.draw(mask.connected_component((point[0] - crop.x, point[1] - crop.y)), (0, 0))
    components = marks.get_bounding_rects()
    marks_bounds = components[0].unionall(components)
    marks_mask = marks.to_surface(setcolor="white", unsetcolor=(0, 0, 0, 0))
    effect = cat.copy()
    effect.blit(marks_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    cat.blit(marks_mask, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    effect = pygame.transform.smoothscale(
        effect.subsurface(marks_bounds),
        (round(marks_bounds.width * scale), round(marks_bounds.height * scale)),
    )
    frames = [pygame.transform.smoothscale(cat, size)]
    eyes = [pygame.Rect(x - crop.x, 704 - crop.y, 190, 190) for x in (360, 693)]
    clean = cat.copy()
    for eye in eyes:
        color = cat.get_at((eye.centerx, eye.top - 3))
        pygame.draw.ellipse(clean, color, eye)
    for openness in (0.65, 0.30, 0):
        frame = clean.copy()
        for eye in eyes:
            if openness:
                stripe = pygame.transform.smoothscale(cat.subsurface(eye), (eye.width, round(eye.height * openness)))
                frame.blit(stripe, stripe.get_rect(center=eye.center))
            else:
                pygame.draw.lines(
                    frame, "#fff9f1", False,
                    [(eye.centerx + x, eye.centery + round(20 * (1 - (x / 65)**2)))
                     for x in range(-65, 66, 5)], width=18,
                )
        frames.append(pygame.transform.smoothscale(frame, size))
    counter = stall.top + round(stall.height * 0.64)
    position = (stall.centerx - round((620 - crop.x) * scale),
                counter - round((counter_y - crop.y) * scale))
    effect_position = (position[0] + round(marks_bounds.centerx * scale),
                       position[1] + round(marks_bounds.centery * scale))
    return frames, position, effect, effect_position


class BaristaBlink:
    def __init__(self):
        self.random = Random()
        self.frame = 0
        self.next_blink = 0

    def start(self, now):
        self.frame = 0
        self.next_blink = now + self.random.randint(3000, 6000)

    def advance(self, now):
        previous = self.frame
        while now >= self.next_blink + 180:
            self.next_blink += 180 + self.random.randint(3000, 6000)
        elapsed = now - self.next_blink
        self.frame = (1, 2, 3, 3, 2, 1)[elapsed // 30] if elapsed >= 0 else 0
        return self.frame != previous


class CafePreview:
    # Include a margin for filtering around the upgrade list and balance.
    upgrade_area = pygame.Rect(30, 154, 452, 537)

    def __init__(self, title, theme, fit_background, size):
        self.title = title
        self.theme = theme
        self.size = size
        self.sign = None
        try:
            sign = load_artwork("cafe/scene/cafe-hanging-sign.png")
        except ArtworkError as error:
            logging.getLogger(__name__).warning("%s", error)
        else:
            bounds = sign.get_bounding_rect(min_alpha=24)
            if bounds.width and bounds.height:
                bounds = bounds.inflate(4, 4).clip(sign.get_rect())
                sign_size = bounds.fit(pygame.Rect(0, 0, 96, 118)).size
                self.sign = pygame.transform.smoothscale(sign.subsurface(bounds), sign_size)
        self.scene_rect = pygame.Rect(515, 26, 553, 659)
        self.scene_area = self.scene_rect.inflate(-10, -10)
        try:
            backdrop = load_artwork("cafe/scene/cafe-scene-background.png", alpha=False)
        except ArtworkError as error:
            logging.getLogger(__name__).warning("%s Using a solid backdrop.", error)
            backdrop = pygame.Surface((1, 1))
            backdrop.fill("#561c29")
        self.backdrop = fit_background(backdrop, self.scene_area.size)
        self.canopy = load_scene_artwork("cafe/scene/cafe-leaf-canopy.png", self.scene_area.width)
        self.floor = load_scene_artwork("cafe/scene/cafe-floor-strip.png", self.scene_area.width)
        self.floor_rect = self.floor.get_rect(bottomleft=(0, self.scene_area.height))
        self.stall = load_scene_artwork("cafe/scene/cafe-stall.png", round(self.scene_area.width * 0.52))
        self.stall_rect = self.stall.get_rect(midbottom=(self.scene_area.width // 2, self.floor_rect.top))
        self.repaired_counter = load_upgrade_artwork(
            "cafe/upgrades/cafe-repaired-counter.png", round(self.stall_rect.width * 0.94), 25,
        )
        self.counter_rect = self.repaired_counter.get_rect(
            midtop=(self.stall_rect.centerx, self.stall_rect.top + round(self.stall_rect.height * 0.635)),
        )
        shelf_edge = self.counter_rect.left
        shelf_top = self.counter_rect.top
        self.shelf_rect = pygame.Rect(shelf_edge - 56, shelf_top, 65, 14)
        self.ceramic_cup = load_upgrade_artwork("cafe/upgrades/cafe-ceramic-cup.png", 32, 22, "Cup")
        # Leave clear spaces for the barista's two paws along the counter edge.
        counter_cup_centers = (0.075, 0.21, 0.50, 0.77)
        cup_centers = (shelf_edge - 26,) + tuple(
            self.counter_rect.left + round(self.counter_rect.width * position)
            for position in counter_cup_centers
        )
        self.ceramic_cup_rects = tuple(
            self.ceramic_cup.get_rect(midbottom=(center, shelf_top + 2))
            for center in cup_centers
        )
        support_anchor = self.stall_rect.left + round(self.stall_rect.width * 0.08)
        self.shelf_support = (
            (shelf_edge - 44, self.shelf_rect.bottom - 2),
            (shelf_edge - 31, self.shelf_rect.bottom - 2),
            (support_anchor, shelf_top + 42),
            (support_anchor, shelf_top + 53),
        )
        self.moka_pot = load_upgrade_artwork("cafe/upgrades/cafe-moka-pot.png", 38, 61, "Moka")
        self.moka_pot_rect = self.moka_pot.get_rect(
            midbottom=(self.stall_rect.left + round(self.stall_rect.width * 0.89), self.counter_rect.top + 2),
        )
        self.barista, self.barista_position, self.reaction, self.reaction_center = place_barista(self.stall_rect)
        self.barista_hitbox = self.barista[0].get_bounding_rect(24).move(self.barista_position).inflate(20, 18)
        self.reaction_started = None
        self.reaction_age = 300
        self.blink = BaristaBlink()
        self.scene = pygame.Surface(self.scene_area.size, pygame.SRCALPHA)
        self.scene_mask = pygame.Surface(self.scene_area.size, pygame.SRCALPHA)
        pygame.draw.rect(self.scene_mask, "white", self.scene_mask.get_rect(), border_radius=18)
        self.leaves = FallingLeaves(
            self.scene_area.size, foreground_mask(self.backdrop), landing_line=self.floor_rect.top,
            stall=self.stall_rect,
        )
        self.fonts = {}
        self.layer = None
        self.layer_key = None
        self.title_font = resolve_font(TITLE_FONT)
        self.earnings_font = pygame.font.Font(self.title_font, 30)
        self.tip_coin = load_scene_artwork("cafe/effects/cafe-tip-coin.png", 38)
        self.lantern = load_upgrade_artwork("cafe/upgrades/cafe-paper-lantern.png", 35, 75, "Lamp")
        self.lantern_rect = self.lantern.get_rect(midtop=(self.stall_rect.left + 5, self.stall_rect.top + 78))
        self.maplewood_banner = load_upgrade_artwork("cafe/upgrades/cafe-maplewood-banner.png", 126, 39, "Café")
        self.maplewood_banner_rect = self.maplewood_banner.get_rect(
            midtop=(self.stall_rect.centerx, self.stall_rect.top + 64),
        )
        sign = load_upgrade_artwork("cafe/upgrades/cafe-maplewood-sign.png", 54, 194, "Café")
        self.maplewood_sign = pygame.transform.rotozoom(sign, -5, 1)
        self.maplewood_sign_rect = self.maplewood_sign.get_rect(
            midbottom=(self.stall_rect.right + 38, self.floor_rect.top),
        )
        self.maplewood_sign_rect.bottom += (
            self.maplewood_sign.get_height() - self.maplewood_sign.get_bounding_rect(24).bottom
        )
        self.garden_stool = load_upgrade_artwork("cafe/upgrades/cafe-garden-stool.png", 68, 61, "Stool")
        # Fill the counter starting from the center, then place the stool beside the tip area.
        self.garden_stool_rects = tuple(
            self.garden_stool.get_rect(
                midbottom=(self.stall_rect.left + round(self.stall_rect.width * position), self.floor_rect.top),
            )
            for position in (0.49, 0.15, 0.83, -0.22)
        )

    @staticmethod
    def upgrade_row(index):
        return pygame.Rect(68, 248 + 56 * index, 375, 50)

    def tip_rect(self, age):
        origin = pygame.Vector2(self.stall_rect.left + 18, self.counter_rect.top - 14)
        ground = self.floor_rect.top - (self.tip_coin.get_height() + 1) // 2
        landing = pygame.Vector2(self.stall_rect.left - 52, ground)
        flight = max(0, min(1, age / TIP_FLIGHT))
        point = origin.lerp(landing, flight)
        point.y -= 42 * 4 * flight * (1 - flight)
        bounce = max(0, min(1, (age - TIP_FLIGHT) / TIP_BOUNCE))
        point.y -= 13 * 4 * bounce * (1 - bounce)
        point.x -= 9 * bounce
        return self.tip_coin.get_rect(center=(round(point.x), round(point.y)))

    def draw_earnings(self, event, origin):
        if event is None:
            return
        started, amount = event
        age = self.leaves.now - started
        if not 0 <= age < EARNING_POP_TIME:
            return
        label = f"+¥{amount:,}"
        opacity = round(255 * min(1, (EARNING_POP_TIME - age) / 400))
        x, y = origin
        y -= round(age * 0.045)
        for color, offset in (("#301621", 2), ("#fff0c2", 0)):
            ink = self.earnings_font.render(label, True, color).convert_alpha()
            ink.set_alpha(opacity)
            self.scene.blit(ink, ink.get_rect(center=(x + offset, y + offset)))

    def draw_scene(self, economy):
        self.drawn_tip_rect = None
        self.scene.blit(self.backdrop, (0, 0))
        self.scene.blit(self.stall, self.stall_rect)
        if MAPLEWOOD_SIGN in economy.purchased:
            self.scene.blit(self.maplewood_banner, self.maplewood_banner_rect)
            self.scene.blit(self.maplewood_sign, self.maplewood_sign_rect)
        if COUNTER_REPAIR in economy.purchased:
            pygame.draw.polygon(self.scene, "#ad6549", self.shelf_support)
            pygame.draw.polygon(self.scene, "#301621", self.shelf_support, width=3)
            pygame.draw.rect(self.scene, "#cd855d", self.shelf_rect, border_radius=7)
            pygame.draw.rect(self.scene, "#301621", self.shelf_rect, width=3, border_radius=7)
            self.scene.blit(self.repaired_counter, self.counter_rect)
        if PAPER_LANTERN in economy.purchased:
            hook = self.lantern_rect.midtop
            pygame.draw.line(self.scene, "#301621", hook, (self.stall_rect.left + 22, hook[1]), 4)
            self.scene.blit(self.lantern, self.lantern_rect)
        self.scene.blit(self.barista[self.blink.frame], self.barista_position)
        if self.reaction_age < 300:
            pop = min(1, self.reaction_age / 70)
            scale = 0.72 + 0.34 * pop
            effect = pygame.transform.smoothscale_by(self.reaction, scale)
            effect.set_alpha(round(255 * min(1, (300 - self.reaction_age) / 170)))
            x, y = self.reaction_center
            self.scene.blit(effect, effect.get_rect(center=(x + round(3 * pop), y - round(2 * pop))))
        if MOKA_POT in economy.purchased:
            self.scene.blit(self.moka_pot, self.moka_pot_rect)
        cup_count = economy.purchased.get(CERAMIC_CUP, 0)
        for cup_rect in self.ceramic_cup_rects[:cup_count]:
            self.scene.blit(self.ceramic_cup, cup_rect)
        self.leaves.draw(self.scene)
        self.scene.blit(self.canopy, (0, 0))
        self.scene.blit(self.floor, self.floor_rect)
        stool_count = economy.purchased.get(GARDEN_STOOL, 0)
        for stool_rect in self.garden_stool_rects[:stool_count]:
            self.scene.blit(self.garden_stool, stool_rect)
        if economy.tip_started is not None:
            self.drawn_tip_rect = self.tip_rect(self.leaves.now - economy.tip_started)
            self.scene.blit(self.tip_coin, self.drawn_tip_rect)
        self.draw_earnings(economy.last_sale, (self.stall_rect.right + 41, self.stall_rect.top + 45))
        self.draw_earnings(economy.last_tip, (self.stall_rect.left - 61, self.floor_rect.top - 35))
        self.scene.blit(self.scene_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return self.scene

    def draw(self, text_scale, economy, hover=None, high_contrast=False):
        layer_key = text_scale, economy.balance, frozenset(economy.purchased.items()), hover, high_contrast
        if self.layer_key == layer_key:
            return self.layer

        layer = pygame.Surface(self.size, pygame.SRCALPHA)
        colors = self.theme.palette
        font_file = self.theme.typography.font_file

        def text(label, size, rect, color=colors.heading_text, *, anchor="midleft", font_path=font_file):
            pixels = round(size * text_scale / 100)
            key = pixels, font_path
            if key not in self.fonts:
                self.fonts[key] = pygame.font.Font(str(font_path) if font_path else None, pixels)
            rendered = self.fonts[key].render(label, True, color)
            fit = min(1, rect.width / max(1, rendered.get_width()), rect.height / rendered.get_height())
            if fit < 1:
                size = (max(1, round(rendered.get_width() * fit)), max(1, round(rendered.get_height() * fit)))
                rendered = pygame.transform.smoothscale(rendered, size)
            bounds = rendered.get_rect(**{anchor: getattr(rect, anchor)})
            layer.blit(rendered, bounds)
            return bounds

        first_line, _, last_word = self.title.rpartition(" ")
        title = text(first_line or last_word, 67, pygame.Rect(37, 22, 355, 66), TITLE_COLOR, font_path=self.title_font)
        if first_line:
            text(last_word, 67, pygame.Rect(title.left, 75, title.width, 66), TITLE_COLOR,
                 anchor="midright", font_path=self.title_font)
        if self.sign is not None:
            layer.blit(self.sign, self.sign.get_rect(midleft=(title.right + 15, 77)))

        upgrades = economy.visible_upgrades()
        list_area = pygame.Rect(35, 160, 441, 0)
        list_area.height = self.upgrade_row(len(upgrades) - 1).bottom + 22 - list_area.top
        pygame.draw.rect(layer, "#eee3d8", list_area, border_radius=19)
        pygame.draw.rect(layer, "#8b7777", list_area, width=3, border_radius=19)
        inset = list_area.inflate(-28, -28)
        dash = "#99857c"
        for start, end in (
            ((inset.left + 6, inset.top), (inset.right - 6, inset.top)),
            ((inset.left + 6, inset.bottom), (inset.right - 6, inset.bottom)),
            ((inset.left, inset.top + 6), (inset.left, inset.bottom - 6)),
            ((inset.right, inset.top + 6), (inset.right, inset.bottom - 6)),
        ):
            draw_dash_line(layer, dash, start, end)
        text("Upgrades", 40, pygame.Rect(68, 186, 345, 43))
        draw_dash_line(layer, dash, (68, 234), (443, 234))
        for row_index, (index, upgrade) in enumerate(upgrades):
            name, description, price = UPGRADES[index]
            row = self.upgrade_row(row_index)
            details = pygame.Rect(row.left + 3, row.top + 3, 254, row.height - 6)
            price_area = pygame.Rect(details.right + 2, row.top, row.right - details.right - 2, row.height)
            count = economy.purchased.get(upgrade, 0)
            if upgrade.quantity_limit > 1:
                name = f"{name} ({count}/{upgrade.quantity_limit})"
            can_buy = economy.can_buy(upgrade)
            color = "#654635" if can_buy else "#59464d"
            pygame.draw.rect(layer, color, row, border_radius=10)
            pygame.draw.rect(layer, colors.panel, details, border_radius=8)
            if row_index == hover:
                outline = self.theme.settings_active_accent if can_buy else colors.panel_border
                if high_contrast:
                    outline = self.theme.strong_focus
                pygame.draw.rect(layer, outline, row, width=3, border_radius=10)
            text(name, 28, pygame.Rect(details.left + 14, row.top + 4, 226, 26))
            text(description, 20, pygame.Rect(details.left + 14, row.top + 29, 226, 19), color="#69574e")
            sold_out = count == upgrade.quantity_limit
            label = "Purchased" if sold_out else f"¥{price:,}"
            text(label, 28, price_area.inflate(-14, -10), "#fff5e9", anchor="center")

        balance = pygame.Rect(35, 623, 441, 61)
        pygame.draw.rect(layer, "#4b303b", balance, border_radius=12)
        text("Balance", 25, pygame.Rect(55, 630, 191, 47), "#fff1d9")
        text(f"¥{economy.balance:,}", 42, pygame.Rect(262, 628, 194, 50), "#fff1d9", anchor="midright")

        pygame.draw.rect(layer, colors.panel_border, self.scene_rect.inflate(12, 12), border_radius=27)
        pygame.draw.rect(layer, "#4b303b", self.scene_rect, border_radius=23)
        self.layer = layer
        self.layer_key = layer_key
        return layer
